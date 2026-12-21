#!/usr/bin/env python3
"""Interactive HTML Option Board & Side-by-Side Review Builder for kinearc Gates 2 & 4.

Generates a single zero-dependency HTML board with:
  - Layered option picking (e.g. Style Frame + LUT Grade + Typography + Pacing)
  - Live "Your Mix" summary bar + one-click Copy box + localStorage persistence
  - Optional Gate 4 side-by-side comparison mode (Approved Style Frame vs Final Render)

Usage:
  python board_forge.py build <board_spec.json> --out <out/gate2-board.html>
  python board_forge.py --self-test
"""
from __future__ import annotations

import argparse
import html
import json
import tempfile
from pathlib import Path
from typing import Any

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__</title>
<style>
:root{--bg:#0f1115;--panel:#171b22;--ink:#f1f5f9;--muted:#94a3b8;--line:#273040;--accent:#3b82f6;--ok:#22c55e}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:500 15px/1.45 system-ui,-apple-system,Segoe UI,sans-serif;padding-bottom:110px}
header{position:sticky;top:0;z-index:20;background:rgba(15,17,21,.95);backdrop-filter:blur(8px);border-bottom:1px solid var(--line);padding:14px 24px;display:flex;gap:16px;align-items:center;justify-content:space-between;flex-wrap:wrap}
h1{margin:0;font-size:20px;letter-spacing:-.02em}
.sub{color:var(--muted);font-size:13px}
main{max-width:1440px;margin:0 auto;padding:20px 24px}
section{margin-bottom:32px}
section h2{font-size:17px;margin:0 0 6px}
section .desc{color:var(--muted);font-size:13px;margin:0 0 14px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(290px,1fr));gap:16px}
.card{background:var(--panel);border:2px solid var(--line);border-radius:12px;overflow:hidden;cursor:pointer;transition:border-color .15s,transform .15s;display:flex;flex-direction:column}
.card:hover{border-color:var(--accent);transform:translateY(-2px)}
.card.picked{border-color:var(--ok);box-shadow:0 0 0 2px rgba(34,197,94,.25)}
.media{background:#090b0f;aspect-ratio:16/9;display:flex;align-items:center;justify-content:center;overflow:hidden}
.media img{width:100%;height:100%;object-fit:contain}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:2px;background:#090b0f}
.pair figure{margin:0;position:relative}
.pair figcaption{position:absolute;left:6px;top:6px;background:rgba(0,0,0,.72);color:#fff;font-size:11px;padding:2px 6px;border-radius:4px}
.pair img{width:100%;height:100%;object-fit:contain;display:block}
.body{padding:12px 14px;display:flex;flex-direction:column;gap:6px;flex:1}
.row{display:flex;align-items:center;justify-content:space-between;gap:8px}
.code{font-weight:700;font-size:13px;color:var(--accent)}
.rec{font-size:11px;background:rgba(59,130,246,.18);color:#93c5fd;padding:2px 7px;border-radius:99px}
.label{font-weight:600;font-size:15px}
.note{color:var(--muted);font-size:13px}
.btn{margin-top:auto;padding:7px 12px;border-radius:8px;border:1px solid var(--line);background:#222834;color:var(--ink);font-weight:600;cursor:pointer}
.card.picked .btn{background:var(--ok);border-color:var(--ok);color:#052e16}
.mixbar{position:fixed;left:0;right:0;bottom:0;z-index:30;background:#131720;border-top:1px solid var(--line);padding:12px 24px;display:flex;gap:14px;align-items:center;justify-content:space-between;flex-wrap:wrap}
.mixtxt{font:500 13px/1.4 ui-monospace,Consolas,monospace;color:#cbd5e1;max-width:72ch;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.actions{display:flex;gap:8px;align-items:center}
.copy-btn{padding:8px 16px;border-radius:8px;border:0;background:var(--accent);color:#fff;font-weight:700;cursor:pointer}
.copy-btn.ok{background:var(--ok);color:#052e16}
textarea.notes{width:100%;margin-top:10px;background:#11151d;border:1px solid var(--line);border-radius:8px;color:var(--ink);padding:8px 10px;font:inherit;min-height:54px}
</style>
</head>
<body>
<header>
  <div><h1>__TITLE__</h1><div class="sub">__SUBTITLE__</div></div>
  <div class="sub" id="status">0 picks saved locally</div>
</header>
<main id="app"></main>
<div class="mixbar">
  <div class="mixtxt" id="mixPreview">Your Mix: (click options above)</div>
  <div class="actions">
    <button class="copy-btn" id="copyBtn">Copy Picks</button>
  </div>
</div>
<script>
const SPEC = __SPEC_JSON__;
const KEY = 'kinearc-board:' + (SPEC.id || SPEC.title || 'default');
let state = {picks:{}, comments:{}};
try { state = Object.assign(state, JSON.parse(localStorage.getItem(KEY) || '{}')); } catch {}

function save(){
  try { localStorage.setItem(KEY, JSON.stringify(state)); } catch {}
  renderBar();
}
function summaryText(){
  const lines = ['== ' + (SPEC.title || 'kinearc board')];
  for (const g of SPEC.groups || []) {
    const p = state.picks[g.id];
    lines.push(g.title + ': ' + (p ? (p.code + ' - ' + p.label) : '(unpicked)'));
    if (state.comments[g.id]) lines.push('  Note: ' + state.comments[g.id]);
  }
  return lines.join('\\n');
}
function renderBar(){
  const count = Object.keys(state.picks).length;
  document.getElementById('status').textContent = count + ' / ' + (SPEC.groups || []).length + ' picked';
  const parts = (SPEC.groups || []).map(g => {
    const p = state.picks[g.id];
    return g.id + '=' + (p ? p.code : '?');
  });
  document.getElementById('mixPreview').textContent = 'Your Mix: ' + parts.join(' | ');
}
function render(){
  const app = document.getElementById('app');
  app.innerHTML = '';
  for (const g of SPEC.groups || []) {
    const sec = document.createElement('section');
    sec.innerHTML = '<h2>' + g.title + '</h2>' + (g.description ? '<p class="desc">' + g.description + '</p>' : '');
    const grid = document.createElement('div');
    grid.className = 'grid';
    for (const o of g.options || []) {
      const card = document.createElement('div');
      const isPicked = state.picks[g.id] && state.picks[g.id].code === o.code;
      card.className = 'card' + (isPicked ? ' picked' : '');
      let mediaHtml = '';
      if (o.before_img && o.after_img) {
        mediaHtml = '<div class="pair"><figure><figcaption>Approved</figcaption><img src="' + o.before_img + '"></figure><figure><figcaption>Final</figcaption><img src="' + o.after_img + '"></figure></div>';
      } else if (o.img) {
        mediaHtml = '<div class="media"><img src="' + o.img + '"></div>';
      }
      card.innerHTML = mediaHtml + '<div class="body"><div class="row"><span class="code">' + o.code + '</span>' + (o.recommended ? '<span class="rec">Recommended</span>' : '') + '</div><div class="label">' + o.label + '</div>' + (o.note ? '<div class="note">' + o.note + '</div>' : '') + '<button class="btn">' + (isPicked ? 'Picked' : 'Pick this') + '</button></div>';
      card.addEventListener('click', () => {
        state.picks[g.id] = {code: o.code, label: o.label};
        save();
        render();
      });
      grid.appendChild(card);
    }
    sec.appendChild(grid);
    const ta = document.createElement('textarea');
    ta.className = 'notes';
    ta.placeholder = 'Optional note for ' + g.title + '...';
    ta.value = state.comments[g.id] || '';
    ta.addEventListener('input', () => { state.comments[g.id] = ta.value; save(); });
    sec.appendChild(ta);
    app.appendChild(sec);
  }
  renderBar();
}
document.getElementById('copyBtn').addEventListener('click', async () => {
  const txt = summaryText();
  try { await navigator.clipboard.writeText(txt); } catch { prompt('Copy your picks:', txt); }
  const b = document.getElementById('copyBtn');
  b.textContent = 'Copied'; b.classList.add('ok');
  setTimeout(() => { b.textContent = 'Copy Picks'; b.classList.remove('ok'); }, 1500);
});
render();
</script>
</body>
</html>
"""


def build_board(spec: dict[str, Any], out_html: Path) -> Path:
    title = html.escape(str(spec.get("title", "kinearc Option Board")))
    subtitle = html.escape(str(spec.get("subtitle", "Pick one option per layer, then click Copy Picks.")))
    rendered = (
        HTML_TEMPLATE
        .replace("__TITLE__", title)
        .replace("__SUBTITLE__", subtitle)
        .replace("__SPEC_JSON__", json.dumps(spec, ensure_ascii=False))
    )
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(rendered, encoding="utf-8")
    return out_html


def self_test() -> None:
    sample = {
        "id": "gate2-test",
        "title": "Gate 2: Style Frames & Grade",
        "groups": [
            {
                "id": "frame",
                "title": "A. Hero Style Frame",
                "options": [
                    {"code": "F1", "label": "Warm Editorial", "recommended": True, "note": "High contrast"},
                    {"code": "F2", "label": "Cool Technical", "note": "Clean slate"},
                ],
            },
            {
                "id": "grade",
                "title": "B. Colour Grade LUT",
                "options": [
                    {"code": "G1", "label": "film-hangat.json", "recommended": True},
                    {"code": "G2", "label": "netral.json"},
                ],
            },
        ],
    }
    with tempfile.TemporaryDirectory() as td:
        out = build_board(sample, Path(td) / "board.html")
        txt = out.read_text(encoding="utf-8")
        assert "Gate 2: Style Frames" in txt and "film-hangat.json" in txt
    print(json.dumps({"ok": True, "self_test": "board_forge passed"}))


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Interactive Gate 2 / Gate 4 Option Board builder for kinearc")
    p.add_argument("--self-test", action="store_true")
    sub = p.add_subparsers(dest="cmd")
    pb = sub.add_parser("build", help="Render a board HTML from a JSON spec")
    pb.add_argument("spec", help="Path to board spec JSON")
    pb.add_argument("--out", required=True, help="Output HTML path")
    args = p.parse_args(argv)
    if args.self_test:
        self_test()
        return 0
    if args.cmd == "build":
        spec = json.loads(Path(args.spec).read_text(encoding="utf-8-sig"))
        out = build_board(spec, Path(args.out))
        print(json.dumps({"ok": True, "out": str(out), "groups": len(spec.get("groups", []))}))
        return 0
    p.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
