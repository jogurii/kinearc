#!/usr/bin/env python3
"""Thin 3D pipeline bridge from kinearc to sibling roblox-forge tools (zero code duplication).

Exposes multi-view 3D generation, mesh cleanup/painting/variants, auto-rigging, and procedural
brick/toy-diorama .glb export directly under `kinearc forge3d <subcommand>`.

Usage:
  python forge3d_bridge.py status
  python forge3d_bridge.py <tool> [args...]
  python forge3d_bridge.py --self-test
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
KINEARC_ROOT = SCRIPTS_DIR.parent

TOOL_MAP: dict[str, tuple[str, str]] = {
    "sheet-split":  ("sheet_split.py", "Split a 4-view concept sheet into clean front/back/left/right PNGs"),
    "views-to-3d":  ("views_to_3d.py", "Generate a .glb mesh from multi-view images via Hunyuan3D-2mv"),
    "mesh-clean":   ("mesh_clean.py", "Clean, center, decimate, and fix normals on raw AI .glb meshes"),
    "mesh-paint":   ("mesh_paint.py", "Re-texture or palette-match a .glb mesh via Blender/UV"),
    "ai-paint":     ("ai_paint.py", "AI-paint an untextured .glb mesh"),
    "mesh-variant": ("mesh_variant.py", "Generate consistent color/material family variants of a .glb"),
    "mesh-reshape": ("mesh_reshape.py", "Reshape proportions of a .glb mesh cleanly"),
    "mesh-fit":     ("mesh_fit.py", "Normalize and fit a .glb mesh to exact scene dimensions"),
    "rig-chains":   ("rig_chains.py", "Auto-rig a 3D character/mascot mesh (UniRig / Blender chains)"),
    "brick-export": ("creatures/brick_mesh_export.py", "Export procedural brick-built spec to beveled .glb"),
    "brick-kit":    ("creatures/brick_kit_export.py", "Export a multi-prop brick diorama kit on one shared texture"),
}


def find_forge_scripts() -> Path | None:
    env_dir = os.environ.get("ROBLOX_FORGE_DIR")
    candidates = []
    if env_dir:
        candidates.append(Path(env_dir) / "scripts")
    candidates.extend([
        KINEARC_ROOT.parent / "roblox-forge" / "scripts",
        Path.home() / ".agents" / "skills" / "roblox-forge" / "scripts",
    ])
    for c in candidates:
        if c.is_dir() and (c / "forge_cli.py").is_file():
            return c.resolve()
    return None


def cmd_status() -> int:
    forge_dir = find_forge_scripts()
    tools_ok = {}
    if forge_dir:
        for name, (rel, _desc) in TOOL_MAP.items():
            tools_ok[name] = (forge_dir / rel).is_file()
    out = {
        "ok": bool(forge_dir and all(tools_ok.values())),
        "roblox_forge_scripts": str(forge_dir) if forge_dir else None,
        "tools_available": sum(1 for v in tools_ok.values() if v),
        "tools_total": len(TOOL_MAP),
        "tools": tools_ok,
    }
    print(json.dumps(out, indent=2))
    return 0 if out["ok"] else 1


def print_help() -> None:
    print("Usage: kinearc forge3d <status|tool> [tool-args...]\n")
    print("Available 3D & brick tools (delegated to sibling roblox-forge):")
    for name, (_rel, desc) in TOOL_MAP.items():
        print(f"  {name:<14} {desc}")


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help", "help"):
        print_help()
        return 0
    if args[0] == "--self-test":
        forge_dir = find_forge_scripts()
        missing = [] if not forge_dir else [k for k, (rel, _) in TOOL_MAP.items() if not (forge_dir / rel).is_file()]
        ok = bool(forge_dir and not missing)
        print(json.dumps({"ok": ok, "self_test": "forge3d_bridge", "forge_dir": str(forge_dir), "missing": missing}))
        return 0 if ok else 1
    if args[0] == "status":
        return cmd_status()

    tool = args[0]
    if tool not in TOOL_MAP:
        print(json.dumps({"ok": False, "error": f"Unknown forge3d tool: {tool}", "available": sorted(TOOL_MAP)}))
        return 2

    forge_dir = find_forge_scripts()
    if not forge_dir:
        print(json.dumps({
            "ok": False,
            "error": "Sibling roblox-forge skill not found. Install roblox-forge in ~/.agents/skills/roblox-forge or set ROBLOX_FORGE_DIR.",
        }))
        return 1

    script_path = forge_dir / TOOL_MAP[tool][0]
    if not script_path.is_file():
        print(json.dumps({"ok": False, "error": f"Script missing: {script_path}"}))
        return 1

    env = os.environ.copy()
    env["PYTHONPATH"] = str(forge_dir) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    proc = subprocess.run([sys.executable, str(script_path), *args[1:]], env=env)
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
