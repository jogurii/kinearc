/**
 * hero-monoliths.js — Second 100% Procedural 3D World: 36 Undulating Optical Glass & Anodized Monoliths.
 * Zero binary assets, deterministic wave choreography for Act III (Half-Time Breather -> Escalation).
 */
import * as THREE from 'three';

function makeChamferedBoxGeometry(w, h, d, bevel = 0.03) {
  const s = new THREE.Shape();
  const hw = w * 0.5 - bevel;
  const hd = d * 0.5 - bevel;
  s.moveTo(-hw, -hd - bevel);
  s.lineTo(hw, -hd - bevel);
  s.quadraticCurveTo(hw + bevel, -hd - bevel, hw + bevel, -hd);
  s.lineTo(hw + bevel, hd);
  s.quadraticCurveTo(hw + bevel, hd + bevel, hw, hd + bevel);
  s.lineTo(-hw, hd + bevel);
  s.quadraticCurveTo(-hw - bevel, hd + bevel, -hw - bevel, hd);
  s.lineTo(-hw - bevel, -hd);
  s.quadraticCurveTo(-hw - bevel, -hd - bevel, -hw, -hd - bevel);

  const geo = new THREE.ExtrudeGeometry(s, {
    depth: h,
    bevelEnabled: true,
    bevelThickness: bevel,
    bevelSize: bevel * 0.85,
    bevelSegments: 2,
  });
  geo.rotateX(-Math.PI * 0.5);
  geo.translate(0, -h * 0.5, 0);
  geo.computeVertexNormals();
  return geo;
}

export function createMonolithArrayRig(scene) {
  const group = new THREE.Group();
  group.visible = false;
  scene.add(group);

  const matCarbon = new THREE.MeshPhysicalMaterial({
    color: 0x12161e, metalness: 0.90, roughness: 0.22, clearcoat: 0.40, clearcoatRoughness: 0.12, envMapIntensity: 1.7,
  });
  const matGlass = new THREE.MeshPhysicalMaterial({
    color: 0x1c4a8a, metalness: 0.10, roughness: 0.04, transparent: true, opacity: 0.56,
    clearcoat: 1.0, clearcoatRoughness: 0.03, envMapIntensity: 3.0,
  });
  const matCopperEdge = new THREE.MeshBasicMaterial({
    color: new THREE.Color(1.0, 0.52, 0.20).multiplyScalar(3.6), toneMapped: false,
  });
  const matCyanCore = new THREE.MeshBasicMaterial({
    color: new THREE.Color(0.28, 0.78, 1.0).multiplyScalar(2.6), toneMapped: false,
  });

  // Reflective dark obsidian mirror-floor beneath the monolith canyon
  const floorGeo = new THREE.PlaneGeometry(34, 34);
  floorGeo.rotateX(-Math.PI * 0.5);
  const floorMat = new THREE.MeshPhysicalMaterial({
    color: 0x07090e, metalness: 0.32, roughness: 0.14, clearcoat: 0.85, clearcoatRoughness: 0.10, envMapIntensity: 1.5,
  });
  const floor = new THREE.Mesh(floorGeo, floorMat);
  floor.position.y = -0.05;
  floor.receiveShadow = true;
  group.add(floor);

  const pillarGeo = makeChamferedBoxGeometry(0.46, 2.2, 0.46, 0.032);
  const capGeo = new THREE.BoxGeometry(0.48, 0.035, 0.48);
  const stripGeo = new THREE.BoxGeometry(0.035, 2.15, 0.035);

  const items = [];
  const cols = 6, rows = 6;
  const spacingX = 0.88;
  const spacingZ = 0.96;

  for (let gx = 0; gx < cols; gx++) {
    for (let gz = 0; gz < rows; gz++) {
      // Leave a slightly wider central optical canyon for the Escalation camera dive!
      const nx = gx - (cols - 1) * 0.5;
      const nz = gz - (rows - 1) * 0.5;
      const canyonOffset = Math.sign(nx) * 0.28;
      const x = nx * spacingX + canyonOffset;
      const z = nz * spacingZ;

      const isGlass = (gx + gz) % 3 === 1;
      const pivot = new THREE.Group();
      pivot.position.set(x, 0.8, z);
      group.add(pivot);

      const mesh = new THREE.Mesh(pillarGeo, isGlass ? matGlass : matCarbon);
      mesh.castShadow = !isGlass;
      mesh.receiveShadow = true;
      pivot.add(mesh);

      // Luminous top accent rim (copper on canyon inner edge, subtle cyan on outer glass)
      if (Math.abs(nx) < 1.2 || isGlass) {
        const cap = new THREE.Mesh(capGeo, Math.abs(nx) < 1.2 ? matCopperEdge : matCyanCore);
        cap.position.y = 1.13;
        pivot.add(cap);
      }
      if (Math.abs(nx) < 0.8 && gz % 2 === 0) {
        const strip = new THREE.Mesh(stripGeo, matCopperEdge);
        strip.position.set(nx < 0 ? 0.23 : -0.23, 0, 0.23);
        pivot.add(strip);
      }

      items.push({ pivot, x, z, nx, nz, isGlass, dist: Math.hypot(x, z) });
    }
  }

  return {
    group,
    update(t, energy01 = 0.35) {
      for (const it of items) {
        const wave = Math.sin(it.dist * 1.15 - t * 2.2) * 0.55 + Math.cos(it.z * 0.9 + t * 1.5) * 0.28;
        const amp = 0.45 + energy01 * 0.85;
        it.pivot.position.y = 0.85 + wave * amp;
        it.pivot.rotation.y = Math.sin(t * 0.7 + it.dist * 0.6) * (0.12 + energy01 * 0.24);
        const sY = 0.82 + (0.28 + 0.28 * Math.sin(it.z * 1.1 - t * 2.6)) * (0.6 + energy01 * 0.8);
        it.pivot.scale.y = Math.max(0.35, sY);
      }
    },
  };
}
