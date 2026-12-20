#!/usr/bin/env python3
"""Design Manifest manager for kinearc (Consistency First + single source of truth across scenes).

Usage:
  python manifest_forge.py init <project_dir> --style <profile> --title "Title" [--aspect 9:16]
  python manifest_forge.py validate <design-manifest.json>
  python manifest_forge.py lock <design-manifest.json> --path <dot.key> --value <json-or-string>
  python manifest_forge.py --self-test
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

VALID_STYLES = (
    "editorial-ui-data",
    "illustrated-explainer",
    "clipper-talking-head",
    "hybrid-face-coded",
    "3d-breakdown-and-map",
    "brick-diorama-3d",
    "pixel-retro-animated",
)


def default_manifest(title: str, style: str, aspect: str = "9:16") -> dict[str, Any]:
    w, h = (1080, 1920) if aspect == "9:16" else (1920, 1080)
    return {
        "schema_version": 1,
        "title": title,
        "updated": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "style_profile": style,
        "pacing_mode": "human-explainer",
        "format": {"aspect": aspect, "width": w, "height": h, "fps": 60, "scale": 1},
        "palette": {"bg": "#0F1115", "surface": "#181C24", "ink": "#F4F6F8", "accent": "#3B82F6", "muted": "#94A3B8"},
        "typography": {"display": "Inter", "body": "Inter", "mono": "JetBrains Mono"},
        "grade": {"look_json": "assets/looks/netral.json", "cube": "assets/looks/netral.cube"},
        "audio": {
            "voice_profile": None,
            "lang": "id",
            "target_lufs": -14.0,
            "bgm_bpm": None,
            "bgm_key": None,
            "sfx_vol": 0.7,
        },
        "gates": {
            "gate1_brief": {"approved": False, "pick": None},
            "gate2_styleframes": {"approved": False, "pick": None},
            "gate3_audio": {"approved": False, "pick": None},
            "gate4_final": {"approved": False, "pick": None},
        },
        "approved_assets": {},
    }


def validate_manifest(data: dict[str, Any]) -> list[str]:
    errs: list[str] = []
    for k in ("title", "style_profile", "format", "palette", "typography", "grade", "audio", "gates"):
        if k not in data:
            errs.append(f"Missing required key: {k}")
    sp = data.get("style_profile")
    if sp and sp not in VALID_STYLES:
        errs.append(f"Unknown style_profile '{sp}'. Expected one of: {', '.join(VALID_STYLES)}")
    fmt = data.get("format", {})
    if isinstance(fmt, dict):
        for dim in ("width", "height"):
            v = fmt.get(dim)
            if not isinstance(v, int) or v <= 0 or v % 2 != 0:
                errs.append(f"format.{dim} must be a positive even integer, got {v!r}")
    return errs


def set_dot_path(data: dict[str, Any], dot_path: str, raw_val: str) -> Any:
    try:
        val = json.loads(raw_val)
    except Exception:
        val = raw_val
    parts = [p for p in dot_path.split(".") if p]
    cur: Any = data
    for p in parts[:-1]:
        if p not in cur or not isinstance(cur[p], dict):
            cur[p] = {}
        cur = cur[p]
    cur[parts[-1]] = val
    data["updated"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    return val


def self_test() -> None:
    with tempfile.TemporaryDirectory() as td:
        mp = Path(td) / "design-manifest.json"
        m = default_manifest("Test Video", "brick-diorama-3d", "9:16")
        assert validate_manifest(m) == []
        set_dot_path(m, "gates.gate2_styleframes.approved", "true")
        set_dot_path(m, "grade.look_json", "assets/looks/film-hangat.json")
        mp.write_text(json.dumps(m, indent=2), encoding="utf-8")
        loaded = json.loads(mp.read_text(encoding="utf-8"))
        assert loaded["gates"]["gate2_styleframes"]["approved"] is True
        assert loaded["grade"]["look_json"] == "assets/looks/film-hangat.json"
    print(json.dumps({"ok": True, "self_test": "manifest_forge passed"}))


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Locked design-manifest.json manager for kinearc")
    p.add_argument("--self-test", action="store_true")
    sub = p.add_subparsers(dest="cmd")

    pi = sub.add_parser("init", help="Create a new design-manifest.json")
    pi.add_argument("dir", help="Project directory")
    pi.add_argument("--style", required=True, choices=VALID_STYLES)
    pi.add_argument("--title", required=True)
    pi.add_argument("--aspect", default="9:16", choices=("9:16", "16:9"))

    pv = sub.add_parser("validate", help="Validate an existing design-manifest.json")
    pv.add_argument("manifest")

    pl = sub.add_parser("lock", help="Lock an approved value at a dotted key path")
    pl.add_argument("manifest")
    pl.add_argument("--path", required=True)
    pl.add_argument("--value", required=True)

    args = p.parse_args(argv)
    if args.self_test:
        self_test()
        return 0
    if args.cmd == "init":
        out = Path(args.dir) / "design-manifest.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        m = default_manifest(args.title, args.style, args.aspect)
        out.write_text(json.dumps(m, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"ok": True, "path": str(out), "style_profile": args.style}))
        return 0
    if args.cmd == "validate":
        mp = Path(args.manifest)
        data = json.loads(mp.read_text(encoding="utf-8-sig"))
        errs = validate_manifest(data)
        print(json.dumps({"ok": len(errs) == 0, "errors": errs}, indent=2))
        return 0 if not errs else 1
    if args.cmd == "lock":
        mp = Path(args.manifest)
        data = json.loads(mp.read_text(encoding="utf-8-sig"))
        val = set_dot_path(data, args.path, args.value)
        errs = validate_manifest(data)
        if errs:
            print(json.dumps({"ok": False, "errors": errs}, indent=2))
            return 1
        mp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"ok": True, "path": str(mp), "locked": {args.path: val}}))
        return 0
    p.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
