#!/usr/bin/env python3
"""
asset3d_forge.py — Auto 3D Prop Generator & Turntable/Orbit Scene Builder for kinearc.

Wraps the shared local AI 3D pipeline (`TripoSR` / `Hunyuan3D-2` via `ai_bridge.py`) AND
provides a fast zero-GPU procedural `.glb` builder (`mannequin`, `monolith`, `sphere`, `torus`)
with automatic origin centering + unit-extent normalization + ready-to-render WebGL2 or Blender
orbit scene presets.
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import struct
import sys
from pathlib import Path
from typing import Any

import numpy as np

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import ai_bridge  # noqa: E402


def _make_box_mesh(cx: float, cy: float, cz: float, sx: float, sy: float, sz: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
    faces = [
        ((0, 0, 1), [(-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]),
        ((0, 0, -1), [(hx, -hy, -hz), (-hx, -hy, -hz), (-hx, hy, -hz), (hx, hy, -hz)]),
        ((1, 0, 0), [(hx, -hy, hz), (hx, -hy, -hz), (hx, hy, -hz), (hx, hy, hz)]),
        ((-1, 0, 0), [(-hx, -hy, -hz), (-hx, -hy, hz), (-hx, hy, hz), (-hx, hy, -hz)]),
        ((0, 1, 0), [(-hx, hy, hz), (hx, hy, hz), (hx, hy, -hz), (-hx, hy, -hz)]),
        ((0, -1, 0), [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, -hy, hz), (-hx, -hy, hz)]),
    ]
    pos: list[list[float]] = []
    nrm: list[list[float]] = []
    idx: list[int] = []
    for normal, verts in faces:
        base = len(pos)
        for vx, vy, vz in verts:
            pos.append([vx + cx, vy + cy, vz + cz])
            nrm.append(list(normal))
        idx.extend([base, base + 1, base + 2, base, base + 2, base + 3])
    return np.array(pos, dtype=np.float32), np.array(nrm, dtype=np.float32), np.array(idx, dtype=np.uint32)


def _make_sphere_mesh(cx: float, cy: float, cz: float, radius: float, segs: int = 20, rings: int = 14) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    pos: list[list[float]] = []
    nrm: list[list[float]] = []
    idx: list[int] = []
    for r in range(rings + 1):
        v = r / rings
        phi = v * math.pi
        for s in range(segs + 1):
            u = s / segs
            theta = u * math.tau
            nx = math.sin(phi) * math.cos(theta)
            ny = math.cos(phi)
            nz = math.sin(phi) * math.sin(theta)
            pos.append([cx + nx * radius, cy + ny * radius, cz + nz * radius])
            nrm.append([nx, ny, nz])
    stride = segs + 1
    for r in range(rings):
        for s in range(segs):
            a = r * stride + s
            b = a + stride
            idx.extend([a, b, a + 1, a + 1, b, b + 1])
    return np.array(pos, dtype=np.float32), np.array(nrm, dtype=np.float32), np.array(idx, dtype=np.uint32)


def _concat_meshes(parts: list[tuple[np.ndarray, np.ndarray, np.ndarray]]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    all_p, all_n, all_i = [], [], []
    offset = 0
    for p, n, i in parts:
        all_p.append(p)
        all_n.append(n)
        all_i.append(i + offset)
        offset += len(p)
    return np.vstack(all_p), np.vstack(all_n), np.concatenate(all_i)


def write_minimal_glb(
    out_glb: str | Path,
    positions: np.ndarray,
    normals: np.ndarray,
    indices: np.ndarray,
    *,
    base_color: tuple[float, float, float, float] = (0.88, 0.86, 0.82, 1.0),
    metallic: float = 0.08,
    roughness: float = 0.58,
) -> Path:
    """Normalize geometry to centered 1.0-unit bounding extent and write a valid binary glTF 2.0 (.glb)."""
    pos = np.asarray(positions, dtype=np.float32).copy()
    nrm = np.asarray(normals, dtype=np.float32).copy()
    idx = np.asarray(indices, dtype=np.uint32).copy()

    pmin = pos.min(axis=0)
    pmax = pos.max(axis=0)
    center = (pmin + pmax) * 0.5
    extent = float(np.max(pmax - pmin)) or 1.0
    pos = (pos - center) / extent

    pos_bytes = pos.tobytes()
    nrm_bytes = nrm.tobytes()
    idx_bytes = idx.tobytes()

    def _pad4(b: bytes) -> bytes:
        rem = len(b) % 4
        return b if rem == 0 else b + b"\x00" * (4 - rem)

    pos_b = _pad4(pos_bytes)
    nrm_b = _pad4(nrm_bytes)
    idx_b = _pad4(idx_bytes)
    bin_blob = pos_b + nrm_b + idx_b

    gltf = {
        "asset": {"version": "2.0", "generator": "kinearc-asset3d"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": "HeroProp"}],
        "materials": [
            {
                "name": "ClayMat",
                "pbrMetallicRoughness": {
                    "baseColorFactor": list(base_color),
                    "metallicFactor": float(metallic),
                    "roughnessFactor": float(roughness),
                },
            }
        ],
        "meshes": [
            {
                "name": "HeroPropMesh",
                "primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1}, "indices": 2, "material": 0}],
            }
        ],
        "buffers": [{"byteLength": len(bin_blob)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(pos_bytes), "target": 34962},
            {"buffer": 0, "byteOffset": len(pos_b), "byteLength": len(nrm_bytes), "target": 34962},
            {"buffer": 0, "byteOffset": len(pos_b) + len(nrm_b), "byteLength": len(idx_bytes), "target": 34963},
        ],
        "accessors": [
            {
                "bufferView": 0,
                "componentType": 5126,
                "count": int(len(pos)),
                "type": "VEC3",
                "min": [float(x) for x in pos.min(axis=0)],
                "max": [float(x) for x in pos.max(axis=0)],
            },
            {"bufferView": 1, "componentType": 5126, "count": int(len(nrm)), "type": "VEC3"},
            {"bufferView": 2, "componentType": 5125, "count": int(len(idx)), "type": "SCALAR"},
        ],
    }
    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(json_bytes) % 4 != 0:
        json_bytes += b" "

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_blob)
    out_p = Path(out_glb).resolve()
    out_p.parent.mkdir(parents=True, exist_ok=True)
    with open(out_p, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total_len))
        f.write(struct.pack("<II", len(json_bytes), 0x4E4F534A))
        f.write(json_bytes)
        f.write(struct.pack("<II", len(bin_blob), 0x004E4942))
        f.write(bin_blob)
    return out_p


def build_procedural_prop(kind: str, out_glb: str | Path) -> dict[str, Any]:
    """Generate a clean matte-clay procedural 3D hero prop (.glb) with zero GPU required."""
    k = (kind or "mannequin").strip().lower()
    if k == "mannequin":
        # Stylized 3D clay explainer mannequin bust + limbs (Zack D. Films / minimalist 3D style)
        parts = [
            _make_sphere_mesh(0.0, 0.72, 0.0, 0.22),       # Head
            _make_box_mesh(0.0, 0.50, 0.0, 0.12, 0.12, 0.12),  # Neck
            _make_box_mesh(0.0, 0.14, 0.0, 0.44, 0.56, 0.24),  # Torso
            _make_box_mesh(-0.32, 0.12, 0.0, 0.13, 0.48, 0.13),  # Left arm
            _make_box_mesh(0.32, 0.12, 0.0, 0.13, 0.48, 0.13),   # Right arm
            _make_box_mesh(-0.13, -0.42, 0.0, 0.15, 0.54, 0.16),  # Left leg
            _make_box_mesh(0.13, -0.42, 0.0, 0.15, 0.54, 0.16),   # Right leg
        ]
        pos, nrm, idx = _concat_meshes(parts)
        color = (0.86, 0.84, 0.80, 1.0)
    elif k == "monolith":
        pos, nrm, idx = _make_box_mesh(0.0, 0.0, 0.0, 0.42, 1.0, 0.16)
        color = (0.14, 0.15, 0.18, 1.0)
    elif k == "sphere":
        pos, nrm, idx = _make_sphere_mesh(0.0, 0.0, 0.0, 0.5, segs=28, rings=18)
        color = (0.82, 0.34, 0.24, 1.0)
    else:
        parts = [
            _make_box_mesh(0.0, 0.0, 0.0, 0.52, 0.52, 0.52),
            _make_sphere_mesh(0.0, 0.42, 0.0, 0.22),
        ]
        pos, nrm, idx = _concat_meshes(parts)
        color = (0.76, 0.78, 0.82, 1.0)

    glb_p = write_minimal_glb(out_glb, pos, nrm, idx, base_color=color)
    return {
        "ok": True,
        "kind": k,
        "glb": str(glb_p),
        "vertices": int(len(pos)),
        "triangles": int(len(idx) // 3),
        "size_bytes": glb_p.stat().st_size,
    }


def emit_turntable_scene(glb_path: str | Path, out_html: str | Path, *, preset: str = "orbit", title: str = "3D PROP") -> Path:
    """Create a self-contained WebGL2 (`kinearc-glb3d.js`) turntable/orbit scene for any `.glb`."""
    glb_p = Path(glb_path).resolve()
    html_p = Path(out_html).resolve()
    html_p.parent.mkdir(parents=True, exist_ok=True)
    craft_dir = REPO_ROOT / "assets" / "craft"
    for mod in ("kinearc-gl3d.js", "kinearc-glb3d.js", "kinearc-camera-fx.js"):
        src = craft_dir / mod
        if src.is_file():
            shutil.copy2(src, html_p.parent / mod)
    if glb_p.parent != html_p.parent:
        shutil.copy2(glb_p, html_p.parent / glb_p.name)

    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8" />
<style>html,body{{margin:0;padding:0;width:100%;height:100%;overflow:hidden;background:#08090c;}}
canvas{{position:fixed;inset:0;width:100vw;height:100vh;display:block;}}</style></head>
<body><canvas id="gl"></canvas><script type="module">
import {{ mat4 }} from "./kinearc-gl3d.js";
import {{ loadGlbMeshes }} from "./kinearc-glb3d.js";
import {{ sampleCameraFx }} from "./kinearc-camera-fx.js";
const q = new URLSearchParams(location.search);
const S = parseFloat(q.get("scale") || "1") || 1;
const W = 1080, H = 1920, TOTAL = 8.0;
const canvas = document.getElementById("gl");
canvas.width = W * S; canvas.height = H * S;
const gl = canvas.getContext("webgl2", {{ antialias: true, alpha: false, preserveDrawingBuffer: true }});
const VS = `#version 300 es
precision highp float;
in vec3 aPos; in vec3 aNorm;
uniform mat4 uMVP; uniform mat4 uModel;
out vec3 vNorm; out vec3 vWorld;
void main() {{
  vec4 wp = uModel * vec4(aPos, 1.0);
  vWorld = wp.xyz; vNorm = normalize(mat3(uModel) * aNorm);
  gl_Position = uMVP * vec4(aPos, 1.0);
}}`;
const FS = `#version 300 es
precision highp float;
in vec3 vNorm; in vec3 vWorld;
uniform vec3 uColor; uniform vec3 uCamPos;
out vec4 fragColor;
void main() {{
  vec3 N = normalize(vNorm); vec3 V = normalize(uCamPos - vWorld);
  vec3 L1 = normalize(vec3(2.8, 3.6, 4.2)); vec3 L2 = normalize(vec3(-3.4, 1.2, 1.8));
  float d1 = max(dot(N, L1), 0.0); float d2 = max(dot(N, L2), 0.0);
  float rim = pow(1.0 - max(dot(N, V), 0.0), 3.0);
  vec3 col = uColor * (0.22 + 0.78 * d1) + vec3(0.62, 0.18, 0.12) * d2 * 0.25 + vec3(0.88, 0.92, 0.98) * rim * 0.24;
  fragColor = vec4(col, 1.0);
}}`;
const mkSh = (t, src) => {{ const s = gl.createShader(t); gl.shaderSource(s, src); gl.compileShader(s); return s; }};
const prog = gl.createProgram();
gl.attachShader(prog, mkSh(gl.VERTEX_SHADER, VS));
gl.attachShader(prog, mkSh(gl.FRAGMENT_SHADER, FS));
gl.linkProgram(prog);
const uMVP = gl.getUniformLocation(prog, "uMVP");
const uModel = gl.getUniformLocation(prog, "uModel");
const uColor = gl.getUniformLocation(prog, "uColor");
const uCamPos = gl.getUniformLocation(prog, "uCamPos");
let gpuMeshes = [];
const seek = (t) => {{
  gl.viewport(0, 0, canvas.width, canvas.height);
  gl.enable(gl.DEPTH_TEST);
  gl.clearColor(0.03, 0.03, 0.04, 1.0);
  gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
  gl.useProgram(prog);
  const fx = sampleCameraFx(t, {{ handheld: 0.22 }});
  const angle = "{preset}" === "zoom" ? 0.35 * Math.sin(t * 0.7) : t * 0.85;
  const dist = "{preset}" === "zoom" ? 2.6 - 0.55 * Math.min(1, t / TOTAL) : 2.35;
  const eye = [Math.sin(angle) * dist + fx.dx * 0.004, 0.24 + fx.dy * 0.004, Math.cos(angle) * dist];
  const proj = mat4.perspective((38 * Math.PI) / 180, W / H, 0.1, 40.0);
  const view = mat4.lookAt(eye, [0, 0, 0], [0, 1, 0]);
  const model = mat4.identity();
  const vp = mat4.multiply(proj, view);
  const mvp = mat4.multiply(vp, model);
  gl.uniformMatrix4fv(uMVP, false, mvp);
  gl.uniformMatrix4fv(uModel, false, model);
  gl.uniform3fv(uCamPos, eye);
  for (const m of gpuMeshes) {{
    gl.uniform3fv(uColor, m.color);
    gl.bindVertexArray(m.vao);
    gl.drawElements(gl.TRIANGLES, m.count, gl.UNSIGNED_INT, 0);
  }}
}};
const ready = loadGlbMeshes("./{glb_p.name}", {{ normalizeSize: 1.0 }}).then((meshes) => {{
  gpuMeshes = meshes.map((m) => {{
    const vao = gl.createVertexArray(); gl.bindVertexArray(vao);
    const pb = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, pb); gl.bufferData(gl.ARRAY_BUFFER, m.positions, gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
    const nb = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, nb); gl.bufferData(gl.ARRAY_BUFFER, m.normals, gl.STATIC_DRAW);
    gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 3, gl.FLOAT, false, 0, 0);
    const ib = gl.createBuffer(); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ib); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, m.indices, gl.STATIC_DRAW);
    gl.bindVertexArray(null);
    return {{ vao, count: m.indices.length, color: m.color || [0.86, 0.84, 0.80] }};
  }});
  seek(parseFloat(q.get("t") || "0") || 0);
}});
window.TOTAL = TOTAL; window.ready = ready; window.renderAt = seek;
window.kinearc = {{ totalDuration: TOTAL, ready, seek }};
</script></body></html>
"""
    html_p.write_text(html, encoding="utf-8")
    return html_p


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="asset3d_forge.py", description="Generate normalized 3D .glb props & WebGL2 orbit scenes for kinearc.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_ai = sub.add_parser("from-image", help="Generate a 3D .glb prop from a reference image via local TripoSR / Hunyuan3D-2.")
    p_ai.add_argument("--image", required=True, help="Reference PNG/JPG image")
    p_ai.add_argument("--out", required=True, help="Output .glb path")
    p_ai.add_argument("--backend", choices=("triposr", "hunyuan"), default="triposr")
    p_ai.add_argument("--scene-out", help="Optional WebGL2 turntable scene HTML to generate alongside .glb")
    p_ai.add_argument("--preset", choices=("orbit", "zoom"), default="orbit")

    p_proc = sub.add_parser("procedural", help="Build an instant offline matte-clay procedural 3D prop (.glb) + optional WebGL2 scene.")
    p_proc.add_argument("--kind", choices=("mannequin", "monolith", "sphere", "totem"), default="mannequin")
    p_proc.add_argument("--out", required=True, help="Output .glb path")
    p_proc.add_argument("--scene-out", help="Optional WebGL2 turntable scene HTML")
    p_proc.add_argument("--preset", choices=("orbit", "zoom"), default="orbit")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "from-image":
        res = ai_bridge.image_to_glb(args.image, args.out, backend=args.backend)
        if args.scene_out and res.get("ok"):
            res["scene_html"] = str(emit_turntable_scene(args.out, args.scene_out, preset=args.preset))
        print(json.dumps(res, indent=2))
        return 0
    if args.command == "procedural":
        res = build_procedural_prop(args.kind, args.out)
        if args.scene_out:
            res["scene_html"] = str(emit_turntable_scene(args.out, args.scene_out, preset=args.preset))
        print(json.dumps(res, indent=2))
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
