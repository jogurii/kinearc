/**
 * kinearc-grade.js: finishing pass for deterministic Three.js scenes (guide: references/grading.md).
 *
 * Takes a linear HDR texture (after motion-blur accumulation) and does, in order:
 * chromatic aberration, halation, ACES tone mapping, sRGB encode, 3D LUT (.cube),
 * vignette, film grain, dither. All colour decisions live in the .cube so the same
 * look can be applied to any footage with FFmpeg `lut3d`; the optics (halation,
 * aberration, vignette, grain) come from the look JSON.
 */
import * as THREE from 'three';

export async function loadCube(url) {
  const text = await (await fetch(url)).text();
  let size = 0;
  const values = [];
  for (const raw of text.split(/\r?\n/)) {
    const line = raw.trim();
    if (!line || line.startsWith('#')) continue;
    if (line.startsWith('LUT_3D_SIZE')) { size = parseInt(line.split(/\s+/)[1], 10); continue; }
    if (/^[A-Z_]/.test(line)) continue;
    const [r, g, b] = line.split(/\s+/).map(Number);
    values.push(r, g, b);
  }
  if (!size || values.length !== size * size * size * 3) {
    throw new Error(`LUT ${url}: expected ${size}^3 entries, got ${values.length / 3}`);
  }
  const data = new Uint16Array(size * size * size * 4);
  for (let i = 0, j = 0; i < values.length; i += 3, j += 4) {
    data[j] = THREE.DataUtils.toHalfFloat(values[i]);
    data[j + 1] = THREE.DataUtils.toHalfFloat(values[i + 1]);
    data[j + 2] = THREE.DataUtils.toHalfFloat(values[i + 2]);
    data[j + 3] = THREE.DataUtils.toHalfFloat(1);
  }
  const tex = new THREE.Data3DTexture(data, size, size, size);
  tex.type = THREE.HalfFloatType;
  tex.format = THREE.RGBAFormat;
  tex.minFilter = tex.magFilter = THREE.LinearFilter;
  tex.wrapS = tex.wrapT = tex.wrapR = THREE.ClampToEdgeWrapping;
  tex.unpackAlignment = 1;
  tex.needsUpdate = true;
  return { texture: tex, size };
}

export async function loadLook(dir, name) {
  const look = await (await fetch(`${dir}/${name}.json`)).json();
  const lut = await loadCube(`${dir}/${name}.cube`);
  return { look, lut };
}

const DEFAULT_OPTICS = {
  halation: 0, halation_radius: 14, halation_threshold: 0.9, halation_color: [1.0, 0.32, 0.12],
  chromatic: 0, vignette: 0, grain: 0, grain_size: 1.4,
};

export function createFinishPass({ width, height, exposure = 0.72, fps = 30 }) {
  const identity = new THREE.Data3DTexture(new Uint8Array([0, 0, 0, 255]), 1, 1, 1);
  identity.needsUpdate = true;
  const material = new THREE.ShaderMaterial({
    uniforms: {
      tHDR: { value: null },
      tLUT: { value: identity },
      uLutSize: { value: 2 },
      uUseLut: { value: 0 },
      uExposure: { value: exposure },
      uRes: { value: new THREE.Vector2(width, height) },
      uFrame: { value: 0 },
      uHalation: { value: 0 },
      uHalRadius: { value: 14 },
      uHalThreshold: { value: 0.9 },
      uHalColor: { value: new THREE.Vector3(1, 0.32, 0.12) },
      uChromatic: { value: 0 },
      uVignette: { value: 0 },
      uGrain: { value: 0 },
      uGrainSize: { value: 1.4 },
    },
    vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }',
    fragmentShader: /* glsl */`
      precision highp float;
      precision highp sampler3D;
      uniform sampler2D tHDR;
      uniform sampler3D tLUT;
      uniform float uLutSize, uUseLut, uExposure, uFrame;
      uniform vec2 uRes;
      uniform float uHalation, uHalRadius, uHalThreshold, uChromatic, uVignette, uGrain, uGrainSize;
      uniform vec3 uHalColor;
      varying vec2 vUv;

      vec3 RRTAndODTFit(vec3 v) {
        vec3 a = v * (v + 0.0245786) - 0.000090537;
        vec3 b = v * (0.983729 * v + 0.4329510) + 0.238081;
        return a / b;
      }
      vec3 acesFilmic(vec3 c) {
        const mat3 inM = mat3(vec3(0.59719, 0.07600, 0.02840), vec3(0.35458, 0.90834, 0.13383), vec3(0.04823, 0.01566, 0.83777));
        const mat3 outM = mat3(vec3(1.60475, -0.10208, -0.00327), vec3(-0.53108, 1.10813, -0.07276), vec3(-0.07367, -0.00605, 1.07602));
        c *= uExposure / 0.6;
        return clamp(outM * RRTAndODTFit(inM * c), 0.0, 1.0);
      }
      vec3 toSRGB(vec3 c) {
        return mix(c * 12.92, 1.055 * pow(c, vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c));
      }
      float hash(vec3 p) {
        p = fract(p * 0.1031);
        p += dot(p, p.zyx + 31.32);
        return fract((p.x + p.y) * p.z);
      }
      float luma(vec3 c) { return dot(c, vec3(0.2126, 0.7152, 0.0722)); }

      void main() {
        vec2 uv = vUv;
        vec2 fromC = uv - 0.5;
        vec3 hdr;
        if (uChromatic > 0.0) {
          vec2 d = fromC * uChromatic;
          hdr = vec3(texture2D(tHDR, uv + d).r, texture2D(tHDR, uv).g, texture2D(tHDR, uv - d).b);
        } else {
          hdr = texture2D(tHDR, uv).rgb;
        }

        if (uHalation > 0.0) {
          vec3 acc = vec3(0.0);
          float wsum = 0.0;
          for (int ring = 1; ring <= 3; ring++) {
            float rad = uHalRadius * float(ring) / 3.0;
            for (int k = 0; k < 8; k++) {
              float a = (float(k) + 0.5 * float(ring)) * 0.7853982;
              vec2 o = vec2(cos(a), sin(a)) * rad / uRes;
              vec3 s = texture2D(tHDR, uv + o).rgb;
              float w = 1.0 / float(ring);
              acc += max(luma(s) - uHalThreshold, 0.0) * w;
              wsum += w;
            }
          }
          hdr += uHalColor * (acc.x / wsum) * uHalation;
        }

        vec3 col = toSRGB(acesFilmic(hdr));

        if (uUseLut > 0.5) {
          vec3 coord = col * ((uLutSize - 1.0) / uLutSize) + 0.5 / uLutSize;
          col = texture(tLUT, coord).rgb;
        }

        if (uVignette > 0.0) {
          vec2 q = fromC * vec2(uRes.x / uRes.y, 1.0);
          float v = smoothstep(0.25, 0.95, length(q) * 1.25);
          col *= 1.0 - uVignette * v;
        }

        if (uGrain > 0.0) {
          vec2 cell = floor(gl_FragCoord.xy / uGrainSize);
          float n = hash(vec3(cell, uFrame)) + hash(vec3(cell + 17.0, uFrame + 3.0)) - 1.0;
          float l = luma(col);
          float mid = 4.0 * l * (1.0 - l);
          col += n * uGrain * (0.35 + 0.65 * mid);
        }

        col += (hash(vec3(gl_FragCoord.xy, uFrame + 91.0)) - 0.5) / 255.0;
        gl_FragColor = vec4(clamp(col, 0.0, 1.0), 1.0);
      }`,
    depthTest: false,
    depthWrite: false,
  });
  const scene = new THREE.Scene();
  scene.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), material));
  const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  const u = material.uniforms;

  return {
    setLook(look, lut, { optics = true } = {}) {
      if (lut) {
        u.tLUT.value = lut.texture;
        u.uLutSize.value = lut.size;
        u.uUseLut.value = 1;
      } else {
        u.uUseLut.value = 0;
      }
      const o = { ...DEFAULT_OPTICS, ...((look && look.optics) || {}) };
      const k = optics ? 1 : 0;
      u.uHalation.value = o.halation * k;
      u.uHalRadius.value = o.halation_radius * (width / 1080);
      u.uHalThreshold.value = o.halation_threshold;
      u.uHalColor.value.set(...o.halation_color);
      u.uChromatic.value = o.chromatic * k;
      u.uVignette.value = o.vignette * k;
      u.uGrain.value = o.grain * k;
      u.uGrainSize.value = o.grain_size * (width / 1080);
    },
    render(renderer, hdrTexture, t) {
      u.tHDR.value = hdrTexture;
      u.uFrame.value = Math.round(t * fps);
      renderer.setRenderTarget(null);
      renderer.render(scene, camera);
    },
  };
}
