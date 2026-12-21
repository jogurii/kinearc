#!/usr/bin/env python3
"""
catalog_forge.py - Reusable Asset & Audio Library Cataloger for kinearc projects.

Scans a shared project asset directory (e.g. brand/ or assets/) for reusable BGM loops,
SFX foley takes, character sprite sheets, 3D models/rooms, fonts, and UI scripts, then emits:
  - CATALOG.json (structured inventory)
  - CATALOG.md   (clean human-readable index)
  - catalog.html (optional interactive browser with inline audio players & sprite previews)

Usage:
  python catalog_forge.py scan brand/ --out-md brand/CATALOG.md --out-html brand/catalog.html
  python catalog_forge.py --self-test
"""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
import tempfile
from typing import Any

CATEGORIES: dict[str, set[str]] = {
    "audio": {".wav", ".mp3", ".m4a", ".ogg", ".flac"},
    "sprites_images": {".png", ".webp", ".jpg", ".jpeg", ".svg"},
    "models_3d": {".glb", ".gltf", ".obj", ".fbx", ".blend"},
    "fonts": {".ttf", ".otf", ".woff", ".woff2"},
    "modules_ui": {".js", ".mjs", ".css"},
}


def scan_catalog(root_dir: Path) -> dict[str, list[dict[str, Any]]]:
    inventory: dict[str, list[dict[str, Any]]] = {k: [] for k in CATEGORIES}
    root = root_dir.resolve()
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part.startswith(".") or part in {"__pycache__", "node_modules"} for part in path.parts):
            continue
        ext = path.suffix.lower()
        rel = path.relative_to(root).as_posix()
        size_kb = round(path.stat().st_size / 1024.0, 1)
        for cat, exts in CATEGORIES.items():
            if ext in exts:
                inventory[cat].append({
                    "path": rel,
                    "name": path.name,
                    "ext": ext,
                    "size_kb": size_kb,
                })
                break
    return inventory


def render_catalog_markdown(root_name: str, inventory: dict[str, list[dict[str, Any]]]) -> str:
    lines = [f"# Reusable Asset Catalog: `{root_name}`", ""]
    total = sum(len(v) for v in inventory.values())
    lines.append(f"Total indexed reusable assets: **{total}**")
    lines.append("")
    for cat, items in inventory.items():
        if not items:
            continue
        lines.append(f"## {cat.replace('_', ' ').title()} ({len(items)})")
        for it in items:
            lines.append(f"- `{it['path']}` ({it['size_kb']} KB)")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def render_catalog_html(root_name: str, inventory: dict[str, list[dict[str, Any]]]) -> str:
    sections: list[str] = []
    for cat, items in inventory.items():
        if not items:
            continue
        cards: list[str] = []
        for it in items:
            rel = html.escape(it["path"], quote=True)
            name = html.escape(it["name"])
            if cat == "audio":
                media = f'<audio controls preload="none" src="{rel}"></audio>'
            elif cat == "sprites_images":
                media = f'<img src="{rel}" alt="{name}" loading="lazy">'
            else:
                media = f'<div class="badge">{html.escape(it["ext"])}</div>'
            cards.append(
                f'<div class="card">{media}<div class="meta"><strong>{name}</strong>'
                f'<span>{rel} ({it["size_kb"]} KB)</span></div></div>'
            )
        sections.append(
            f'<section><h2>{html.escape(cat.replace("_", " ").title())} ({len(items)})</h2>'
            f'<div class="grid">{"".join(cards)}</div></section>'
        )

    return (
        "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
        f"<title>Catalog - {html.escape(root_name)}</title>"
        "<style>"
        "body{margin:0;padding:24px;background:#0e1218;color:#eef2f7;font:500 14px/1.4 system-ui,sans-serif}"
        "h1{margin:0 0 18px;font-size:20px}h2{margin:24px 0 10px;font-size:15px;color:#93c5fd}"
        ".grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:12px}"
        ".card{background:#161c26;border:1px solid #263144;border-radius:10px;padding:12px;display:flex;flex-direction:column;gap:8px}"
        ".card img{max-height:140px;object-fit:contain;background:#0b0f15;border-radius:6px;padding:6px;image-rendering:pixelated}"
        ".card audio{width:100%}.badge{padding:18px;text-align:center;background:#0b0f15;border-radius:6px;font-family:monospace;color:#38bdf8}"
        ".meta{display:flex;flex-direction:column;gap:2px;word-break:break-all}.meta span{font-size:11px;color:#94a3b8}"
        "</style></head><body>"
        f"<h1>Reusable Asset Catalog: {html.escape(root_name)}</h1>"
        + "".join(sections)
        + "</body></html>"
    )


def run_self_test() -> int:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "audio").mkdir()
        (root / "sprites").mkdir()
        (root / "audio" / "bgm_loop.wav").write_bytes(b"RIFF0000")
        (root / "sprites" / "host_idle.png").write_bytes(b"\x89PNG")
        inv = scan_catalog(root)
        assert len(inv["audio"]) == 1 and len(inv["sprites_images"]) == 1
        md = render_catalog_markdown("brand", inv)
        doc = render_catalog_html("brand", inv)
        assert "bgm_loop.wav" in md and "<audio controls" in doc
    print("[catalog_forge] self-test passed")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Scan reusable project assets into CATALOG.md / JSON / HTML.")
    sub = parser.add_subparsers(dest="command")
    p_scan = sub.add_parser("scan", help="Scan a directory of reusable assets")
    p_scan.add_argument("root", help="Directory to scan (e.g. brand/)")
    p_scan.add_argument("--out-md", help="Output markdown path (e.g. brand/CATALOG.md)")
    p_scan.add_argument("--out-json", help="Optional output JSON inventory path")
    p_scan.add_argument("--out-html", help="Optional interactive HTML browser path")
    parser.add_argument("--self-test", action="store_true", help="Run built-in self-test")
    args = parser.parse_args()

    if args.self_test:
        return run_self_test()
    if args.command != "scan":
        parser.error("Use `scan <dir>` or `--self-test`.")

    root = Path(args.root)
    if not root.is_dir():
        raise FileNotFoundError(f"Catalog root not found: {root}")
    inv = scan_catalog(root)
    total = sum(len(v) for v in inv.values())

    if args.out_md:
        out_md = Path(args.out_md)
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_text(render_catalog_markdown(root.name, inv), encoding="utf-8")
    if args.out_json:
        out_json = Path(args.out_json)
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(inv, indent=2), encoding="utf-8")
    if args.out_html:
        out_html = Path(args.out_html)
        out_html.parent.mkdir(parents=True, exist_ok=True)
        out_html.write_text(render_catalog_html(root.name, inv), encoding="utf-8")

    print(f"[catalog_forge] Indexed {total} reusable assets from {root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
