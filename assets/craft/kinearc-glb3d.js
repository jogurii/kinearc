/**
 * kinearc-glb3d.js — Zero-Dependency Binary glTF 2.0 (.glb) Loader for kinearc WebGL2 Scenes.
 * Parses TripoSR / Hunyuan3D / Blender `.glb` exports into flat vertex/normal/index arrays
 * ready for deterministic `window.kinearc.seek(t)` rendering with zero npm dependencies.
 */

const GLB_MAGIC = 0x46546c67; // "glTF"
const CHUNK_JSON = 0x4e4f534a; // "JSON"
const CHUNK_BIN = 0x004e4942; // "BIN\0"

const TYPE_COMPONENTS = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 };
const COMP_BYTES = { 5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4 };

function readAccessor(gltf, binView, accessorIdx) {
  const acc = gltf.accessors[accessorIdx];
  const bv = gltf.bufferViews[acc.bufferView];
  const comps = TYPE_COMPONENTS[acc.type] || 1;
  const bpc = COMP_BYTES[acc.componentType] || 4;
  const baseOffset = (bv.byteOffset || 0) + (acc.byteOffset || 0);
  const stride = bv.byteStride || comps * bpc;
  const count = acc.count;

  const out = acc.componentType === 5126 ? new Float32Array(count * comps) : new Uint32Array(count * comps);
  for (let i = 0; i < count; i++) {
    const row = baseOffset + i * stride;
    for (let c = 0; c < comps; c++) {
      const off = row + c * bpc;
      let v = 0;
      if (acc.componentType === 5126) v = binView.getFloat32(off, true);
      else if (acc.componentType === 5125) v = binView.getUint32(off, true);
      else if (acc.componentType === 5123) v = binView.getUint16(off, true);
      else if (acc.componentType === 5121) v = binView.getUint8(off);
      else if (acc.componentType === 5122) v = binView.getInt16(off, true);
      else if (acc.componentType === 5120) v = binView.getInt8(off);
      out[i * comps + c] = v;
    }
  }
  return out;
}

function computeFlatNormals(positions, indices) {
  const norms = new Float32Array(positions.length);
  for (let i = 0; i < indices.length; i += 3) {
    const i0 = indices[i] * 3;
    const i1 = indices[i + 1] * 3;
    const i2 = indices[i + 2] * 3;
    const ax = positions[i1] - positions[i0];
    const ay = positions[i1 + 1] - positions[i0 + 1];
    const az = positions[i1 + 2] - positions[i0 + 2];
    const bx = positions[i2] - positions[i0];
    const by = positions[i2 + 1] - positions[i0 + 1];
    const bz = positions[i2 + 2] - positions[i0 + 2];
    const nx = ay * bz - az * by;
    const ny = az * bx - ax * bz;
    const nz = ax * by - ay * bx;
    for (const idx of [i0, i1, i2]) {
      norms[idx] += nx;
      norms[idx + 1] += ny;
      norms[idx + 2] += nz;
    }
  }
  for (let i = 0; i < norms.length; i += 3) {
    const len = Math.hypot(norms[i], norms[i + 1], norms[i + 2]) || 1;
    norms[i] /= len;
    norms[i + 1] /= len;
    norms[i + 2] /= len;
  }
  return norms;
}

function mat4FromNode(node) {
  if (Array.isArray(node.matrix) && node.matrix.length === 16) {
    return new Float32Array(node.matrix);
  }
  const t = node.translation || [0, 0, 0];
  const r = node.rotation || [0, 0, 0, 1]; // [x, y, z, w]
  const s = node.scale || [1, 1, 1];
  const [x, y, z, w] = r;
  const x2 = x + x, y2 = y + y, z2 = z + z;
  const xx = x * x2, xy = x * y2, xz = x * z2;
  const yy = y * y2, yz = y * z2, zz = z * z2;
  const wx = w * x2, wy = w * y2, wz = w * z2;
  return new Float32Array([
    (1 - (yy + zz)) * s[0], (xy + wz) * s[0], (xz - wy) * s[0], 0,
    (xy - wz) * s[1], (1 - (xx + zz)) * s[1], (yz + wx) * s[1], 0,
    (xz + wy) * s[2], (yz - wx) * s[2], (1 - (xx + yy)) * s[2], 0,
    t[0], t[1], t[2], 1,
  ]);
}

function mulMat4(a, b) {
  const o = new Float32Array(16);
  for (let c = 0; c < 4; c++) {
    const b0 = b[c * 4], b1 = b[c * 4 + 1], b2 = b[c * 4 + 2], b3 = b[c * 4 + 3];
    o[c * 4]     = a[0] * b0 + a[4] * b1 + a[8]  * b2 + a[12] * b3;
    o[c * 4 + 1] = a[1] * b0 + a[5] * b1 + a[9]  * b2 + a[13] * b3;
    o[c * 4 + 2] = a[2] * b0 + a[6] * b1 + a[10] * b2 + a[14] * b3;
    o[c * 4 + 3] = a[3] * b0 + a[7] * b1 + a[11] * b2 + a[15] * b3;
  }
  return o;
}

function transformPositionsAndNormals(positions, normals, m) {
  const outP = new Float32Array(positions.length);
  const outN = new Float32Array(normals.length);
  for (let i = 0; i < positions.length; i += 3) {
    const px = positions[i], py = positions[i + 1], pz = positions[i + 2];
    outP[i]     = m[0] * px + m[4] * py + m[8]  * pz + m[12];
    outP[i + 1] = m[1] * px + m[5] * py + m[9]  * pz + m[13];
    outP[i + 2] = m[2] * px + m[6] * py + m[10] * pz + m[14];

    const nx = normals[i], ny = normals[i + 1], nz = normals[i + 2];
    const rx = m[0] * nx + m[4] * ny + m[8]  * nz;
    const ry = m[1] * nx + m[5] * ny + m[9]  * nz;
    const rz = m[2] * nx + m[6] * ny + m[10] * nz;
    const ln = Math.hypot(rx, ry, rz) || 1;
    outN[i] = rx / ln; outN[i + 1] = ry / ln; outN[i + 2] = rz / ln;
  }
  return { positions: outP, normals: outN };
}

/**
 * Fetch and parse a `.glb` asset into normalized WebGL2 mesh primitives centered at the origin,
 * applying full glTF node hierarchy transforms.
 */
export async function loadGlbMeshes(url, { normalizeSize = 2.0 } = {}) {
  const resp = await fetch(url);
  if (!resp.ok) throw new Error(`Failed to fetch GLB ${url}: HTTP ${resp.status}`);
  const buf = await resp.arrayBuffer();
  const dv = new DataView(buf);
  if (dv.getUint32(0, true) !== GLB_MAGIC) {
    throw new Error(`Invalid GLB header in ${url}`);
  }

  let offset = 12;
  let gltf = null;
  let binSlice = null;
  while (offset + 8 <= buf.byteLength) {
    const chunkLen = dv.getUint32(offset, true);
    const chunkType = dv.getUint32(offset + 4, true);
    const start = offset + 8;
    if (chunkType === CHUNK_JSON) {
      const txt = new TextDecoder("utf-8").decode(new Uint8Array(buf, start, chunkLen));
      gltf = JSON.parse(txt);
    } else if (chunkType === CHUNK_BIN) {
      binSlice = new DataView(buf, start, chunkLen);
    }
    offset = start + chunkLen;
  }
  if (!gltf || !binSlice) {
    throw new Error(`GLB ${url} is missing JSON or BIN chunk`);
  }

  // Compute world matrix per glTF node
  const nodes = gltf.nodes || [];
  const worldMats = new Array(nodes.length);
  const hasParent = new Array(nodes.length).fill(false);
  for (const n of nodes) {
    for (const ch of n.children || []) hasParent[ch] = true;
  }
  const ident = new Float32Array([1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1]);
  const visit = (idx, parentMat) => {
    const wm = mulMat4(parentMat, mat4FromNode(nodes[idx]));
    worldMats[idx] = wm;
    for (const ch of nodes[idx].children || []) visit(ch, wm);
  };
  for (let i = 0; i < nodes.length; i++) {
    if (!hasParent[i]) visit(i, ident);
  }

  const meshes = [];
  let minX = Infinity, minY = Infinity, minZ = Infinity;
  let maxX = -Infinity, maxY = -Infinity, maxZ = -Infinity;

  const pushMesh = (mesh, wm, nodeName) => {
    for (const prim of mesh.primitives || []) {
      if (prim.attributes?.POSITION === undefined) continue;
      const rawPos = readAccessor(gltf, binSlice, prim.attributes.POSITION);
      const count = rawPos.length / 3;
      const indices =
        prim.indices !== undefined
          ? readAccessor(gltf, binSlice, prim.indices)
          : Uint32Array.from({ length: count }, (_, i) => i);
      const rawNorm =
        prim.attributes.NORMAL !== undefined
          ? readAccessor(gltf, binSlice, prim.attributes.NORMAL)
          : computeFlatNormals(rawPos, indices);
      const { positions, normals } = transformPositionsAndNormals(rawPos, rawNorm, wm);

      const mat = prim.material !== undefined ? gltf.materials?.[prim.material] : null;
      const pbr = mat?.pbrMetallicRoughness || {};
      const color = pbr.baseColorFactor ? pbr.baseColorFactor.slice(0, 3) : [0.78, 0.82, 0.90];
      const metallic = pbr.metallicFactor !== undefined ? pbr.metallicFactor : 0.25;
      const roughness = pbr.roughnessFactor !== undefined ? pbr.roughnessFactor : 0.45;

      for (let i = 0; i < positions.length; i += 3) {
        if (positions[i] < minX) minX = positions[i];
        if (positions[i] > maxX) maxX = positions[i];
        if (positions[i + 1] < minY) minY = positions[i + 1];
        if (positions[i + 1] > maxY) maxY = positions[i + 1];
        if (positions[i + 2] < minZ) minZ = positions[i + 2];
        if (positions[i + 2] > maxZ) maxZ = positions[i + 2];
      }

      meshes.push({ name: nodeName || mesh.name || "mesh", positions, normals, indices, color, metallic, roughness });
    }
  };

  if (nodes.length > 0) {
    for (let i = 0; i < nodes.length; i++) {
      if (nodes[i].mesh !== undefined) {
        pushMesh(gltf.meshes[nodes[i].mesh], worldMats[i] || ident, nodes[i].name);
      }
    }
  } else {
    for (const mesh of gltf.meshes || []) pushMesh(mesh, ident, mesh.name);
  }

  if (normalizeSize > 0 && meshes.length > 0 && Number.isFinite(minX)) {
    const cx = (minX + maxX) * 0.5;
    const cy = (minY + maxY) * 0.5;
    const cz = (minZ + maxZ) * 0.5;
    const span = Math.max(maxX - minX, maxY - minY, maxZ - minZ, 1e-5);
    const scale = normalizeSize / span;
    for (const m of meshes) {
      for (let i = 0; i < m.positions.length; i += 3) {
        m.positions[i] = (m.positions[i] - cx) * scale;
        m.positions[i + 1] = (m.positions[i + 1] - cy) * scale;
        m.positions[i + 2] = (m.positions[i + 2] - cz) * scale;
      }
    }
  }
  return meshes;
}
