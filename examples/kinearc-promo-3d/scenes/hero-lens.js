/**
 * hero-lens.js — 100% Procedural Three.js Cinema Prime Lens + Stage Softbox Rig.
 * Zero binary .glb assets, zero external dependencies; pure deterministic geometry.
 */
import * as THREE from 'three';

function makeKnurledRingGeometry(rBase, toothHeight, depth, teeth) {
  const shape = new THREE.Shape();
  const steps = teeth * 2;
  for (let i = 0; i <= steps; i++) {
    const a = (i / steps) * Math.PI * 2;
    const r = rBase + (i % 2 === 0 ? toothHeight : 0);
    const x = Math.cos(a) * r;
    const y = Math.sin(a) * r;
    if (i === 0) shape.moveTo(x, y);
    else shape.lineTo(x, y);
  }
  const hole = new THREE.Path();
  hole.absarc(0, 0, rBase - 0.08, 0, Math.PI * 2, true);
  shape.holes.push(hole);

  const geo = new THREE.ExtrudeGeometry(shape, {
    depth,
    bevelEnabled: true,
    bevelThickness: 0.012,
    bevelSize: 0.008,
    bevelSegments: 2,
    curveSegments: 1,
  });
  geo.translate(0, 0, -depth * 0.5);
  geo.computeVertexNormals();
  return geo;
}

function makeBeveledTubeGeometry(rOuter, rInner, depth, bevel = 0.014, segs = 72) {
  const h = depth * 0.5;
  const b = Math.min(bevel, (rOuter - rInner) * 0.35, h * 0.4);
  const pts = [
    new THREE.Vector2(rInner, -h + b),
    new THREE.Vector2(rInner + b, -h),
    new THREE.Vector2(rOuter - b, -h),
    new THREE.Vector2(rOuter, -h + b),
    new THREE.Vector2(rOuter, h - b),
    new THREE.Vector2(rOuter - b, h),
    new THREE.Vector2(rInner + b, h),
    new THREE.Vector2(rInner, h - b),
    new THREE.Vector2(rInner, -h + b),
  ];
  const geo = new THREE.LatheGeometry(pts, segs);
  geo.rotateX(Math.PI * 0.5); // align lathe Y axis to local +Z optical axis
  return geo;
}

function makeMeniscusGeometry(radius, domeHeight, rings = 20, segs = 64) {
  const pts = [];
  for (let i = 0; i <= rings; i++) {
    const f = i / rings;
    const r = f * radius;
    const y = domeHeight * (1 - f * f);
    pts.push(new THREE.Vector2(r, y));
  }
  pts.push(new THREE.Vector2(radius, -0.025));
  pts.push(new THREE.Vector2(0, -0.025));
  const geo = new THREE.LatheGeometry(pts, segs);
  geo.rotateX(Math.PI * 0.5);
  return geo;
}

export function buildStageEnvMap(renderer) {
  const pmrem = new THREE.PMREMGenerator(renderer);
  const envScene = new THREE.Scene();
  envScene.background = new THREE.Color(0x0b0e16);

  const addPanel = (pos, target, w, h, color, intensity) => {
    const geo = new THREE.PlaneGeometry(w, h);
    const col = new THREE.Color(color).multiplyScalar(intensity);
    const mat = new THREE.MeshBasicMaterial({ color: col, side: THREE.DoubleSide, toneMapped: false });
    const mesh = new THREE.Mesh(geo, mat);
    mesh.position.set(...pos);
    mesh.lookAt(...target);
    envScene.add(mesh);
  };

  // Sculpted high-contrast stage softboxes (calibrated so metallic midtones & curved glass pop!)
  addPanel([-3.0, 3.3, -3.2], [0, 0.78, 0], 4.6, 2.8, 0xffe4c4, 11.5);  // Warm tungsten Key
  addPanel([3.4, 2.6, 2.8], [0, 0.78, 0], 3.8, 2.0, 0x7ac8ff, 9.5);     // Crisp cyan Rim
  addPanel([3.0, 1.3, -2.6], [0, 0.78, 0], 3.2, 2.0, 0xffb370, 5.2);    // Front-right warm fill
  addPanel([0.0, 4.9, -0.2], [0, 0.78, 0], 5.6, 1.6, 0xeef4ff, 5.5);    // Overhead specular strip
  addPanel([-3.8, 1.4, 2.2], [0, 0.78, 0], 3.0, 1.8, 0x5c82b8, 3.6);    // Rear-left cool fill

  const rt = pmrem.fromScene(envScene, 0.032);
  pmrem.dispose();
  return rt.texture;
}

function makeBrushedSlateTexture() {
  const c = document.createElement('canvas');
  c.width = 512; c.height = 512;
  const g = c.getContext('2d');
  const rad = g.createRadialGradient(256, 256, 18, 256, 256, 256);
  rad.addColorStop(0.0, '#2a303c');
  rad.addColorStop(0.45, '#171b23');
  rad.addColorStop(1.0, '#090b0f');
  g.fillStyle = rad;
  g.fillRect(0, 0, 512, 512);
  // Subtle concentric machined rings
  g.strokeStyle = 'rgba(255,255,255,0.035)';
  for (let r = 24; r < 250; r += 8) {
    g.lineWidth = (r % 24 === 0) ? 1.2 : 0.6;
    g.beginPath();
    g.arc(256, 256, r, 0, Math.PI * 2);
    g.stroke();
  }
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 8;
  return tex;
}

export function createCinemaLensRig(scene) {
  const mats = {
    anodized: new THREE.MeshPhysicalMaterial({
      color: 0x161920, metalness: 0.88, roughness: 0.26, clearcoat: 0.22, clearcoatRoughness: 0.14, envMapIntensity: 1.55,
    }),
    matteGrip: new THREE.MeshStandardMaterial({
      color: 0x0d0f14, metalness: 0.42, roughness: 0.46, envMapIntensity: 1.2,
    }),
    steel: new THREE.MeshStandardMaterial({
      color: 0xb6beca, metalness: 0.96, roughness: 0.20, envMapIntensity: 1.6,
    }),
    copper: new THREE.MeshPhysicalMaterial({
      color: 0xe68a46, metalness: 0.95, roughness: 0.18, clearcoat: 0.35, clearcoatRoughness: 0.12, envMapIntensity: 1.8,
    }),
    brass: new THREE.MeshStandardMaterial({
      color: 0xefc25a, metalness: 0.96, roughness: 0.18, envMapIntensity: 1.6,
    }),
    glass: new THREE.MeshPhysicalMaterial({
      color: 0x0c1e38, metalness: 0.12, roughness: 0.025, transparent: true, opacity: 0.34,
      ior: 1.54, reflectivity: 1.0, clearcoat: 1.0, clearcoatRoughness: 0.02, envMapIntensity: 3.4,
      depthWrite: false,
    }),
    innerGlass: new THREE.MeshPhysicalMaterial({
      color: 0x163878, metalness: 0.15, roughness: 0.04, transparent: true, opacity: 0.42,
      clearcoat: 1.0, clearcoatRoughness: 0.04, envMapIntensity: 2.6, depthWrite: false,
    }),
    iris: new THREE.MeshStandardMaterial({
      color: 0x181b22, metalness: 0.90, roughness: 0.32, envMapIntensity: 1.3,
    }),
    tally: new THREE.MeshBasicMaterial({
      color: new THREE.Color(1.0, 0.48, 0.12).multiplyScalar(5.8), toneMapped: false,
    }),
    coreGlow: new THREE.MeshBasicMaterial({
      color: new THREE.Color(0.28, 0.78, 1.0).multiplyScalar(3.4), toneMapped: false,
    }),
    slate: new THREE.MeshPhysicalMaterial({
      map: makeBrushedSlateTexture(), color: 0xffffff, metalness: 0.18, roughness: 0.24,
      clearcoat: 0.55, clearcoatRoughness: 0.18, envMapIntensity: 1.25,
    }),
  };

  const rig = new THREE.Group();
  scene.add(rig);

  // Hero lens root tilted slightly upward pointing toward front-left/camera (+Z in local)
  const root = new THREE.Group();
  root.position.set(0, 0.78, 0);
  // Match Blender's angled hero posture: pointing forward-left and slightly elevated
  root.rotation.set(THREE.MathUtils.degToRad(-12), THREE.MathUtils.degToRad(-28), 0);
  rig.add(root);

  const addMesh = (geo, mat, pos = [0, 0, 0], rot = [0, 0, 0], parent = root, shadow = true) => {
    const m = new THREE.Mesh(geo, mat);
    m.position.set(...pos);
    m.rotation.set(...rot);
    m.castShadow = shadow;
    m.receiveShadow = true;
    parent.add(m);
    return m;
  };

  // 1. Rear PL stainless mount + 6 brass hex bolts
  addMesh(makeBeveledTubeGeometry(0.49, 0.12, 0.22, 0.015, 64), mats.steel, [0, 0, -0.78]);
  addMesh(makeBeveledTubeGeometry(0.57, 0.44, 0.14, 0.014, 64), mats.anodized, [0, 0, -0.63]);
  const boltGeo = new THREE.CylinderGeometry(0.032, 0.032, 0.045, 6);
  boltGeo.rotateX(Math.PI * 0.5);
  for (let i = 0; i < 6; i++) {
    const a = (i / 6) * Math.PI * 2 + 0.25;
    addMesh(boltGeo, mats.brass, [Math.cos(a) * 0.41, Math.sin(a) * 0.41, -0.68]);
  }

  // 2. Main anodized barrel + copper signature collar
  addMesh(makeBeveledTubeGeometry(0.625, 0.48, 1.12, 0.018, 72), mats.anodized, [0, 0, -0.04]);
  addMesh(makeBeveledTubeGeometry(0.652, 0.595, 0.068, 0.010, 72), mats.copper, [0, 0, -0.42]);

  // 3. Rotating Aperture Gear Ring (44 cinema follow-focus teeth)
  const apertureRing = new THREE.Group();
  apertureRing.position.set(0, 0, -0.22);
  root.add(apertureRing);
  addMesh(makeKnurledRingGeometry(0.635, 0.034, 0.13, 44), mats.matteGrip, [0, 0, 0], [0, 0, 0], apertureRing);
  const pinGeo = new THREE.CylinderGeometry(0.022, 0.022, 0.05, 16);
  pinGeo.rotateZ(Math.PI * 0.5);
  addMesh(pinGeo, mats.copper, [0.665, 0, 0], [0, 0, 0], apertureRing);

  // 4. Rotating Knurled Focus Ring (68 machined grip ribs + 4 steel witness tabs + glowing amber tally LED)
  const focusRing = new THREE.Group();
  focusRing.position.set(0, 0, 0.16);
  root.add(focusRing);
  addMesh(makeKnurledRingGeometry(0.66, 0.030, 0.34, 68), mats.anodized, [0, 0, 0], [0, 0, 0], focusRing);
  const tabGeo = new THREE.CylinderGeometry(0.024, 0.024, 0.36, 12);
  tabGeo.rotateX(Math.PI * 0.5);
  for (let i = 0; i < 4; i++) {
    const a = (i / 4) * Math.PI * 2;
    addMesh(tabGeo, mats.steel, [Math.cos(a) * 0.692, Math.sin(a) * 0.692, 0], [0, 0, 0], focusRing);
  }
  const ledGeo = new THREE.CylinderGeometry(0.026, 0.026, 0.075, 16);
  ledGeo.rotateZ(Math.PI * 0.5);
  addMesh(ledGeo, mats.tally, [0.698, 0, 0.08], [0, 0, 0], focusRing, false);

  // 5. Front Cine Hood / Matte Bezel + Copper Filter Lip + Internal Baffles
  addMesh(makeBeveledTubeGeometry(0.73, 0.56, 0.28, 0.018, 72), mats.anodized, [0, 0, 0.62]);
  addMesh(makeBeveledTubeGeometry(0.745, 0.685, 0.055, 0.008, 72), mats.copper, [0, 0, 0.755]);
  addMesh(makeBeveledTubeGeometry(0.57, 0.50, 0.06, 0.006, 64), mats.matteGrip, [0, 0, 0.56]);
  addMesh(makeBeveledTubeGeometry(0.51, 0.45, 0.06, 0.006, 64), mats.matteGrip, [0, 0, 0.46]);

  // 6. 9-Blade Mechanical Iris + Glowing Cyan Optical Core
  const irisBlades = [];
  const bladeGeo = new THREE.BoxGeometry(0.28, 0.14, 0.012);
  for (let i = 0; i < 9; i++) {
    const a = (i / 9) * Math.PI * 2;
    const pivot = new THREE.Group();
    pivot.position.set(Math.cos(a) * 0.36, Math.sin(a) * 0.36, 0.24);
    pivot.rotation.z = a;
    root.add(pivot);
    const blade = new THREE.Mesh(bladeGeo, mats.iris);
    blade.position.set(-0.04, 0.05, 0);
    pivot.add(blade);
    irisBlades.push({ pivot, baseA: a });
  }
  const coreGeo = new THREE.CylinderGeometry(0.21, 0.21, 0.025, 48);
  coreGeo.rotateX(Math.PI * 0.5);
  addMesh(coreGeo, mats.coreGlow, [0, 0, 0.09], [0, 0, 0], root, false);

  // 7. Curved Coated Optical Glass Elements
  addMesh(makeMeniscusGeometry(0.44, 0.10, 16, 64), mats.innerGlass, [0, 0, 0.32], [0, 0, 0], root, false);
  addMesh(makeMeniscusGeometry(0.54, 0.145, 20, 64), mats.glass, [0, 0, 0.48], [0, 0, 0], root, false);

  // 8. Architectural Dark Slate Stage Plinth + Grounded Cradle + Subtle Under-Bounce Glow
  const plinthGeo = new THREE.CylinderGeometry(2.85, 2.90, 0.22, 96);
  const plinth = new THREE.Mesh(plinthGeo, mats.slate);
  plinth.position.set(0, -0.11, 0);
  plinth.receiveShadow = true;
  rig.add(plinth);

  const cradleGeo = new THREE.BoxGeometry(0.74, 0.22, 0.58);
  const cradle = new THREE.Mesh(cradleGeo, mats.matteGrip);
  cradle.position.set(0, 0.11, 0);
  cradle.rotation.y = THREE.MathUtils.degToRad(-28);
  cradle.castShadow = true;
  cradle.receiveShadow = true;
  rig.add(cradle);

  // 9. Subtle floating optical dust motes in key beam (28 deterministic points)
  const moteCount = 28;
  const motePos = new Float32Array(moteCount * 3);
  for (let i = 0; i < moteCount; i++) {
    const s = i * 1.6180339;
    motePos[i * 3] = Math.sin(s * 3.7) * 2.4;
    motePos[i * 3 + 1] = 0.25 + ((i * 0.37) % 1.0) * 1.85;
    motePos[i * 3 + 2] = Math.cos(s * 2.9) * 2.4;
  }
  const moteGeo = new THREE.BufferGeometry();
  moteGeo.setAttribute('position', new THREE.BufferAttribute(motePos, 3));
  const moteMat = new THREE.PointsMaterial({
    color: 0xffd6a8, size: 0.022, transparent: true, opacity: 0.38, depthWrite: false,
  });
  const motes = new THREE.Points(moteGeo, moteMat);
  rig.add(motes);

  const wireMat = new THREE.MeshBasicMaterial({
    color: 0x2458ff, wireframe: true, transparent: true, opacity: 0.78, toneMapped: false,
  });
  const savedMats = [];
  root.traverse((o) => {
    if (o.isMesh) savedMats.push([o, o.material]);
  });

  return {
    rig,
    root,
    focusRing,
    apertureRing,
    motes,
    mats,
    setWireframe(on) {
      for (const [mesh, orig] of savedMats) {
        mesh.material = on ? wireMat : orig;
      }
      plinth.visible = !on;
      cradle.visible = !on;
    },
    setIris(open01) {
      const k = Math.max(0, Math.min(1, open01));
      for (const b of irisBlades) {
        b.pivot.rotation.z = b.baseA + 0.22 + (1 - k) * 0.52;
      }
      mats.coreGlow.color.setRGB(0.28, 0.78, 1.0).multiplyScalar(1.8 + k * 3.0);
    },
  };
}
