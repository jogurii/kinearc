/**
 * kinearc-camera.js - Deterministic Cinematic Three.js Camera Presets & Anti-Flicker Helpers.
 *
 * Zero external dependencies; works with any Three.js module passed into the helper functions.
 * Eliminates robotic ping-pong camera sway, 3D floor moire/flicker, shadow acne, and z-fighting.
 */

export function clamp01(x) {
  return Math.max(0, Math.min(1, x));
}

export function easeInOutCubic(t) {
  const u = clamp01(t);
  return u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2;
}

export function easeOutQuart(t) {
  const u = clamp01(t);
  return 1 - Math.pow(1 - u, 4);
}

export function easeInOutQuint(t) {
  const u = clamp01(t);
  return u < 0.5 ? 16 * u * u * u * u * u : 1 - Math.pow(-2 * u + 2, 5) / 2;
}

function lerp(a, b, t) {
  return a + (b - a) * t;
}

function lerpVec3(a, b, t) {
  return [lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)];
}

/**
 * Apply deterministic cinematic camera choreography onto a Three.js PerspectiveCamera.
 *
 * @param {object} camera - THREE.PerspectiveCamera
 * @param {object} shot - { preset, fromPos, toPos, fromLook, toLook, fovFrom, fovTo, drift }
 * @param {number} progress - Normalized shot progress in [0..1]
 * @param {number} t - Global timeline time in seconds (for optional micro-breathing)
 */
export function applyCameraPreset(camera, shot, progress, t = 0) {
  const p = clamp01(progress);
  const preset = shot.preset || "slowPushIn";
  let k = easeInOutCubic(p);
  if (preset === "whipPan") k = easeInOutQuint(p);
  else if (preset === "rackFocusCut" || preset === "establishingDolly") k = easeOutQuart(p);
  else if (preset === "povInsert") k = easeOutQuart(Math.min(1, p * 1.4));

  const pos = lerpVec3(shot.fromPos, shot.toPos || shot.fromPos, k);
  const look = lerpVec3(shot.fromLook, shot.toLook || shot.fromLook, k);

  // Subtle deterministic handheld micro-breath (never dizzying pendulum sway)
  const drift = shot.drift ?? (preset === "subtleHandheld" ? 0.025 : 0.006);
  if (drift > 0) {
    pos[0] += Math.sin(t * 0.85) * drift;
    pos[1] += Math.cos(t * 0.62) * drift * 0.65;
  }

  camera.position.set(pos[0], pos[1], pos[2]);
  camera.lookAt(look[0], look[1], look[2]);

  if (shot.fovFrom && shot.fovTo && Math.abs(shot.fovFrom - shot.fovTo) > 0.01) {
    camera.fov = lerp(shot.fovFrom, shot.fovTo, k);
    camera.updateProjectionMatrix();
  }
}

/**
 * Configure Three.js renderer + camera frustum to prevent floor flicker, z-fighting, and shadow acne.
 */
export function configureCleanRenderer(THREE, renderer, camera, { width = 1080, height = 1920, pixelRatio = 1 } = {}) {
  renderer.setSize(width, height, false);
  renderer.setPixelRatio(pixelRatio);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  if ("outputColorSpace" in renderer && THREE.SRGBColorSpace) {
    renderer.outputColorSpace = THREE.SRGBColorSpace;
  }
  // Keep near/far frustum tight (avoid 0.001..10000 depth precision loss that causes floor flicker)
  if (camera) {
    camera.near = Math.max(0.15, camera.near || 0.15);
    camera.far = Math.min(120, camera.far || 80);
    camera.updateProjectionMatrix();
  }
}

/**
 * Apply anti-flicker mipmap + anisotropic filtering to 3D architectural floor/wall textures.
 * Keep NearestFilter for hero 2D pixel sprites, NOT for receding perspective floors which shimmer.
 */
export function applyFloorAntiFlicker(THREE, texture, renderer) {
  texture.generateMipmaps = true;
  texture.minFilter = THREE.LinearMipmapLinearFilter;
  texture.magFilter = THREE.LinearFilter;
  if (renderer && renderer.capabilities && typeof renderer.capabilities.getMaxAnisotropy === "function") {
    texture.anisotropy = Math.min(16, renderer.capabilities.getMaxAnisotropy());
  }
  texture.needsUpdate = true;
  return texture;
}

/**
 * Apply polygonOffset + clean shadow bias on floor rugs, posters, decals, or stacked trim meshes
 * so coplanar planes never z-fight or flicker during camera motion.
 */
export function preventZFighting(material, { factor = -1, units = -2 } = {}) {
  material.polygonOffset = true;
  material.polygonOffsetFactor = factor;
  material.polygonOffsetUnits = units;
  material.needsUpdate = true;
  return material;
}

/**
 * Tune directional/spot shadow maps to eliminate surface shadow acne flicker on floors & furniture.
 */
export function configureCleanShadowLight(light, { mapSize = 2048, bias = -0.0005, normalBias = 0.03 } = {}) {
  light.castShadow = true;
  light.shadow.mapSize.width = mapSize;
  light.shadow.mapSize.height = mapSize;
  light.shadow.bias = bias;
  light.shadow.normalBias = normalBias;
  return light;
}
