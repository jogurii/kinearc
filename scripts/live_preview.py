#!/usr/bin/env python3
"""
live_preview.py - Zero-Wait Interactive Live Preview Player for kinearc scenes.

Lets creators review animation, staging, captions, transitions, mobile 360px legibility,
and synced preview audio in real time in the browser BEFORE running a 60fps MP4 render.

Usage:
  python live_preview.py --scene scene.html --duration 60 --audio preview_audio.mp3 --out preview_live.html
  python live_preview.py --scene scene.html --duration 60 --shots shots.json --width 1080 --height 1920 --out preview_live.html
  python live_preview.py --self-test
"""

from __future__ import annotations

import argparse
import html
import json
import tempfile
from pathlib import Path
from typing import Any

PREVIEW_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__</title>
<style>
:root{--bg:#0b0e14;--panel:#141923;--ink:#f1f5f9;--muted:#94a3b8;--line:#263042;--accent:#38bdf8;--ok:#22c55e}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:500 14px/1.4 system-ui,-apple-system,Segoe UI,sans-serif;height:100vh;display:grid;grid-template-columns:1fr 310px;overflow:hidden}
.stage-wrap{display:flex;align-items:center;justify-content:center;padding:18px;background:radial-gradient(circle at 50% 45%,#151c29 0%,#0b0e14 75%);position:relative;overflow:hidden}
.viewport{position:relative;background:#000;box-shadow:0 24px 64px rgba(0,0,0,.65);border:1px solid var(--line);border-radius:10px;overflow:hidden;transform-origin:center center}
.viewport iframe{border:0;display:block;width:100%;height:100%;pointer-events:none}
.safe-overlay{position:absolute;inset:0;pointer-events:none;display:none}
.safe-overlay.on{display:block}
.safe-box{position:absolute;left:6.6%;right:13.8%;top:11.4%;bottom:18.7%;border:2px dashed rgba(56,189,248,.65);background:rgba(56,189,248,.04)}
.grid-overlay{position:absolute;inset:0;pointer-events:none;display:none;background-image:linear-gradient(to right,rgba(250,204,21,.28) 1px,transparent 1px),linear-gradient(to bottom,rgba(250,204,21,.28) 1px,transparent 1px);background-size:33.333% 33.333%}
.grid-overlay.on{display:block}
.grid-overlay::after{content:'';position:absolute;left:0;right:0;top:50%;height:1px;background:rgba(248,113,113,.5)}
aside{background:var(--panel);border-left:1px solid var(--line);padding:16px;display:flex;flex-direction:column;gap:14px;overflow-y:auto}
h1{margin:0;font-size:16px;letter-spacing:-.01em}
.meta{font-size:12px;color:var(--muted)}
.controls{display:flex;gap:8px;flex-wrap:wrap}
button{background:#1e2636;color:var(--ink);border:1px solid var(--line);border-radius:7px;padding:7px 11px;font:600 13px/1 system-ui,sans-serif;cursor:pointer}
button:hover{border-color:var(--accent)}
button.primary{background:var(--accent);color:#06121f;border-color:var(--accent)}
button.active{background:rgba(56,189,248,.16);border-color:var(--accent);color:var(--accent)}
.scrubber{display:flex;flex-direction:column;gap:6px}
input[type=range]{width:100%;accent-color:var(--accent)}
.time-row{display:flex;justify-content:space-between;font-family:ui-monospace,Consolas,monospace;font-size:12px;color:var(--muted)}
.shots{display:flex;flex-direction:column;gap:6px}
.shots h2{margin:4px 0 2px;font-size:12px;text-transform:uppercase;letter-spacing:.08em;color:var(--muted)}
.shot-btn{text-align:left;display:flex;justify-content:space-between;align-items:center;padding:8px 10px;font-size:12px}
.shot-btn span.t{font-family:ui-monospace,Consolas,monospace;color:var(--accent);font-size:11px}
.status{font-size:12px;padding:8px 10px;border-radius:7px;background:#0f141d;border:1px solid var(--line);color:var(--muted)}
@media(max-width:860px){body{grid-template-columns:1fr;grid-template-rows:1fr auto;height:auto;overflow:auto}.stage-wrap{min-height:65vh}}
</style>
</head>
<body>
<div class="stage-wrap" id="stageWrap">
  <div class="viewport" id="viewport">
    <iframe id="sceneFrame" src="__SCENE_URL__"></iframe>
    <div class="safe-overlay" id="safeOverlay"><div class="safe-box"></div></div>
    <div class="grid-overlay" id="gridOverlay"></div>
  </div>
</div>
<aside>
  <div>
    <h1>__TITLE__</h1>
    <div class="meta" id="metaInfo"></div>
  </div>
  <div class="status" id="statusBox">Loading scene...</div>
  <div class="controls">
    <button class="primary" id="playBtn">Play (Space)</button>
    <button id="stepBack">-1f</button>
    <button id="stepFwd">+1f</button>
    <button id="resetBtn">0:00</button>
  </div>
  <div class="scrubber">
    <input type="range" id="scrub" min="0" max="1000" value="0" step="1">
    <div class="time-row"><span id="curTime">00:00.00</span><span id="totTime">00:00.00</span></div>
  </div>
  <div class="controls">
    <button id="mobileBtn">360px Phone Check</button>
    <button id="safeBtn">9:16 Safe Zone</button>
    <button id="gridBtn">Alignment Grid</button>
  </div>
  <div class="shots" id="shotsWrap"></div>
  <audio id="audioEl" preload="auto" style="display:none"></audio>
</aside>
<script>
const CFG = __CFG_JSON__;
const frame = document.getElementById('sceneFrame');
const viewport = document.getElementById('viewport');
const stageWrap = document.getElementById('stageWrap');
const statusBox = document.getElementById('statusBox');
const playBtn = document.getElementById('playBtn');
const scrub = document.getElementById('scrub');
const curTimeEl = document.getElementById('curTime');
const totTimeEl = document.getElementById('totTime');
const audioEl = document.getElementById('audioEl');
const mobileBtn = document.getElementById('mobileBtn');
const safeBtn = document.getElementById('safeBtn');
const safeOverlay = document.getElementById('safeOverlay');
const gridBtn = document.getElementById('gridBtn');
const gridOverlay = document.getElementById('gridOverlay');

let curT = 0;
let playing = false;
let mobileMode = false;
let rafId = null;
let lastWall = 0;
let ready = false;

document.getElementById('metaInfo').textContent = CFG.width + 'x' + CFG.height + ' @ ' + CFG.fps + 'fps | ' + CFG.duration.toFixed(2) + 's';
totTimeEl.textContent = fmtTime(CFG.duration);

if (CFG.audio) {
  audioEl.src = CFG.audio;
}

function fmtTime(sec) {
  const s = Math.max(0, Number(sec) || 0);
  const m = Math.floor(s / 60);
  const rem = s - m * 60;
  return String(m).padStart(2, '0') + ':' + rem.toFixed(2).padStart(5, '0');
}

function layoutViewport() {
  viewport.style.width = CFG.width + 'px';
  viewport.style.height = CFG.height + 'px';
  const pad = 36;
  const maxW = mobileMode ? 360 : Math.max(240, stageWrap.clientWidth - pad);
  const maxH = mobileMode ? 640 : Math.max(240, stageWrap.clientHeight - pad);
  const scale = Math.min(maxW / CFG.width, maxH / CFG.height, 1);
  viewport.style.transform = 'scale(' + scale.toFixed(4) + ')';
}
window.addEventListener('resize', layoutViewport);
layoutViewport();

function seekScene(t) {
  curT = Math.max(0, Math.min(CFG.duration, t));
  curTimeEl.textContent = fmtTime(curT);
  scrub.value = String(Math.round((curT / Math.max(0.001, CFG.duration)) * 1000));
  try {
    const win = frame.contentWindow;
    if (win && win.kinearc && typeof win.kinearc.seek === 'function') {
      win.kinearc.seek(curT);
    } else if (win && typeof win.renderAt === 'function') {
      win.renderAt(curT);
    }
  } catch (err) {
    statusBox.textContent = 'Seek error: ' + err.message;
  }
}

function stopPlay() {
  playing = false;
  playBtn.textContent = 'Play (Space)';
  if (rafId) cancelAnimationFrame(rafId);
  rafId = null;
  if (CFG.audio && !audioEl.paused) audioEl.pause();
}

function tick(now) {
  if (!playing) return;
  if (CFG.audio && !audioEl.paused && Number.isFinite(audioEl.currentTime)) {
    seekScene(audioEl.currentTime);
  } else {
    const dt = Math.min(0.1, (now - lastWall) / 1000);
    lastWall = now;
    seekScene(curT + dt);
  }
  if (curT >= CFG.duration - 0.002) {
    stopPlay();
    return;
  }
  rafId = requestAnimationFrame(tick);
}

function togglePlay() {
  if (!ready) return;
  if (playing) {
    stopPlay();
    return;
  }
  if (curT >= CFG.duration - 0.05) curT = 0;
  playing = true;
  playBtn.textContent = 'Pause (Space)';
  lastWall = performance.now();
  if (CFG.audio) {
    audioEl.currentTime = curT;
    audioEl.play().catch(() => {});
  }
  rafId = requestAnimationFrame(tick);
}

playBtn.addEventListener('click', togglePlay);
document.getElementById('resetBtn').addEventListener('click', () => { stopPlay(); seekScene(0); });
document.getElementById('stepBack').addEventListener('click', () => { stopPlay(); seekScene(curT - 1 / CFG.fps); });
document.getElementById('stepFwd').addEventListener('click', () => { stopPlay(); seekScene(curT + 1 / CFG.fps); });
scrub.addEventListener('input', () => {
  stopPlay();
  seekScene((Number(scrub.value) / 1000) * CFG.duration);
});
mobileBtn.addEventListener('click', () => {
  mobileMode = !mobileMode;
  mobileBtn.classList.toggle('active', mobileMode);
  layoutViewport();
});
safeBtn.addEventListener('click', () => {
  safeOverlay.classList.toggle('on');
  safeBtn.classList.toggle('active', safeOverlay.classList.contains('on'));
});
gridBtn.addEventListener('click', () => {
  gridOverlay.classList.toggle('on');
  gridBtn.classList.toggle('active', gridOverlay.classList.contains('on'));
});

window.addEventListener('keydown', (e) => {
  if (e.code === 'Space') { e.preventDefault(); togglePlay(); }
  else if (e.code === 'ArrowLeft') { e.preventDefault(); stopPlay(); seekScene(curT - (e.shiftKey ? 1.0 : 1 / CFG.fps)); }
  else if (e.code === 'ArrowRight') { e.preventDefault(); stopPlay(); seekScene(curT + (e.shiftKey ? 1.0 : 1 / CFG.fps)); }
});

const shotsWrap = document.getElementById('shotsWrap');
if (Array.isArray(CFG.shots) && CFG.shots.length) {
  const h = document.createElement('h2');
  h.textContent = 'Shot Jumps';
  shotsWrap.appendChild(h);
  for (const s of CFG.shots) {
    const b = document.createElement('button');
    b.className = 'shot-btn';
    b.innerHTML = '<span>' + (s.label || 'Shot') + '</span><span class="t">' + fmtTime(s.time) + '</span>';
    b.addEventListener('click', () => {
      stopPlay();
      seekScene(Number(s.time) || 0);
    });
    shotsWrap.appendChild(b);
  }
}

frame.addEventListener('load', async () => {
  try {
    const win = frame.contentWindow;
    if (win && win.kinearc && win.kinearc.ready) await win.kinearc.ready;
    else if (win && win.ready) await win.ready;
    ready = true;
    statusBox.textContent = 'Ready (live seek active)';
    seekScene(0);
  } catch (err) {
    statusBox.textContent = 'Scene init failed: ' + err.message;
  }
});
</script>
</body>
</html>
"""


def build_live_preview(
    *,
    scene_url: str,
    duration: float,
    out_path: Path,
    audio_url: str | None = None,
    width: int = 1080,
    height: int = 1920,
    fps: float = 60.0,
    title: str = "kinearc Live Preview",
    shots: list[dict[str, Any]] | None = None,
) -> Path:
    cfg = {
        "duration": float(duration),
        "audio": audio_url or "",
        "width": int(width),
        "height": int(height),
        "fps": float(fps),
        "shots": shots or [],
    }
    doc = (
        PREVIEW_TEMPLATE
        .replace("__TITLE__", html.escape(title))
        .replace("__SCENE_URL__", html.escape(scene_url, quote=True))
        .replace("__CFG_JSON__", json.dumps(cfg, ensure_ascii=False))
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(doc, encoding="utf-8")
    return out_path


def run_self_test() -> int:
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "preview_live.html"
        build_live_preview(
            scene_url="scene.html",
            duration=45.5,
            audio_url="preview_audio.mp3",
            shots=[{"label": "Hook", "time": 0.0}, {"label": "Reveal", "time": 12.5}],
            out_path=out,
        )
        text = out.read_text(encoding="utf-8")
        assert "window.kinearc" in text or "win.kinearc.seek" in text
        assert "360px Phone Check" in text
        assert "preview_audio.mp3" in text
    print("[live_preview] self-test passed")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate zero-wait interactive live preview player for a kinearc scene.")
    parser.add_argument("--scene", help="Relative URL or filename of the scene HTML (served over http)")
    parser.add_argument("--duration", type=float, default=60.0, help="Total scene duration in seconds")
    parser.add_argument("--audio", help="Optional relative URL to fast preview audio track (.mp3/.wav)")
    parser.add_argument("--shots", help="Optional JSON file listing shot jumps: [{\"label\": \"...\", \"time\": 0.0}]")
    parser.add_argument("--width", type=int, default=1080, help="Scene width in px (default 1080)")
    parser.add_argument("--height", type=int, default=1920, help="Scene height in px (default 1920)")
    parser.add_argument("--fps", type=float, default=60.0, help="Scene frame rate (default 60)")
    parser.add_argument("--title", default="kinearc Live Preview", help="Preview window title")
    parser.add_argument("--out", help="Output preview HTML path")
    parser.add_argument("--self-test", action="store_true", help="Run built-in self-test")
    args = parser.parse_args()

    if args.self_test:
        return run_self_test()
    if not args.scene or not args.out:
        parser.error("--scene and --out are required unless --self-test is passed.")

    shots: list[dict[str, Any]] = []
    if args.shots:
        raw_shots = json.loads(Path(args.shots).read_text(encoding="utf-8-sig"))
        if isinstance(raw_shots, list):
            shots = raw_shots

    out = build_live_preview(
        scene_url=args.scene,
        duration=args.duration,
        audio_url=args.audio,
        width=args.width,
        height=args.height,
        fps=args.fps,
        title=args.title,
        shots=shots,
        out_path=Path(args.out),
    )
    print(f"[live_preview] Wrote interactive preview -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
