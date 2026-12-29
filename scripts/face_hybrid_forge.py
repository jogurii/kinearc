#!/usr/bin/env python3
"""
face_hybrid_forge.py — Talking-Head Clipper &
Hybrid Face + Coded Animation Production Toolkit for kinearc.

Subcommands:
  1. `prepare`: Trims long dead pauses from a talking-head video (preserving natural human breaths),
                aligns millisecond word timestamps (`faster-whisper`), and extracts `voice_envelope.json`.
  2. `compose`: Generates a ready-to-render `kinearc.project.json` + deterministic HTML overlay scene
                layering clean anti-pill captions, subtle punch-in zooms, floating coded UI/diagram cards,
                and optional full-screen coded animation cutaways on top of the real speaker footage.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import storyboard_compiler  # noqa: E402
import voice_engine  # noqa: E402


def _probe_video(path: Path) -> dict[str, Any]:
    raw = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-show_entries",
            "stream=width,height,r_frame_rate,codec_type",
            "-of",
            "json",
            str(path),
        ],
        text=True,
    )
    data = json.loads(raw)
    dur = float((data.get("format") or {}).get("duration") or 0.0)
    w, h = 1080, 1920
    for st in data.get("streams") or []:
        if st.get("codec_type") == "video":
            w = int(st.get("width") or 1080)
            h = int(st.get("height") or 1920)
            break
    return {"duration": round(dur, 4), "width": w, "height": h}


def prepare_talking_head(
    video_path: str | Path,
    out_dir: str | Path,
    *,
    lang: str = "id",
    trim_pauses: bool = True,
    min_silence: float = 0.72,
    pad_sec: float = 0.14,
    whisper_model: str = "small",
    skip_align: bool = False,
) -> dict[str, Any]:
    """
    Prepare a real talking-head video for Clipper or Hybrid Face+Coded editing:
      - Normalizes to 1080x1920 vertical 9:16 (crop-fill) with natural pause trimming (keeps human breath!)
      - Extracts 48 kHz clean voice WAV + optional `faster-whisper` `words.json` + 60fps `voice_envelope.json`.
    """
    src_p = Path(video_path).resolve()
    if not src_p.is_file():
        raise FileNotFoundError(f"Talking-head video not found: {src_p}")
    out_p = Path(out_dir).resolve()
    out_p.mkdir(parents=True, exist_ok=True)
    audio_dir = out_p / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)

    working_vid = out_p / "face_plate.mp4"
    if trim_pauses:
        tmp_tight = out_p / "_face_tight.mp4"
        res_cut = subprocess.run(
            [
                sys.executable,
                str(SCRIPTS_DIR / "audio_mix.py"),
                "cut-pauses",
                "--input",
                str(src_p),
                "--out",
                str(tmp_tight),
                "--threshold",
                "-34",
                "--min_silence",
                str(min_silence),
                "--pad",
                str(pad_sec),
            ],
            capture_output=True,
            text=True,
        )
        plate_src = tmp_tight if (res_cut.returncode == 0 and tmp_tight.is_file()) else src_p
    else:
        plate_src = src_p

    # Vertical 9:16 crop-fill encode cleanly at 60fps (preserves smooth playback under HTML overlay)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(plate_src),
            "-vf",
            "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=60",
            "-c:v",
            "libx264",
            "-crf",
            "17",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "256k",
            "-movflags",
            "+faststart",
            str(working_vid),
        ],
        check=True,
    )
    tmp_tight_p = out_p / "_face_tight.mp4"
    if tmp_tight_p.is_file():
        tmp_tight_p.unlink()

    voice_wav = audio_dir / "voice.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(working_vid), "-vn", "-ac", "2", "-ar", "48000", str(voice_wav)],
        check=True,
    )

    info = _probe_video(working_vid)
    words_p = audio_dir / "words.json"
    if not skip_align:
        aligned = voice_engine.align_audio_faster_whisper(voice_wav, language=lang, model_size=whisper_model)
        aligned["beats"] = [{"id": "main", "start": 0.0, "end": info["duration"], "duration": info["duration"]}]
        words_p.write_text(json.dumps(aligned, indent=2, ensure_ascii=False), encoding="utf-8")
    elif not words_p.is_file():
        words_p.write_text(
            json.dumps({"language": lang, "duration": info["duration"], "beats": [], "words": []}, indent=2),
            encoding="utf-8",
        )

    env_p = audio_dir / "voice_envelope.json"
    voice_engine.extract_voice_envelope(voice_wav, words_json=words_p, out_json=env_p, fps=60)
    return {
        "ok": True,
        "face_plate": str(working_vid),
        "voice_wav": str(voice_wav),
        "words_json": str(words_p),
        "envelope_json": str(env_p),
        "duration": info["duration"],
    }


def compose_face_project(
    face_plate: str | Path,
    out_dir: str | Path,
    *,
    mode: str = "hybrid",
    words_json: str | Path | None = None,
    voice_wav: str | Path | None = None,
    bgm_wav: str | Path | None = None,
    hook_title: str = "",
    cards_json: str | Path | None = None,
) -> dict[str, Any]:
    """
    Build a deterministic `kinearc.project.json` + HTML overlay scene for:
      - `clipper`: clean floating captions, subtle top hook, floating B-roll cards.
      - `hybrid`: speaker footage + floating coded macOS/diagram UI windows & full-screen cutaways.
    """
    plate_p = Path(face_plate).resolve()
    if not plate_p.is_file():
        raise FileNotFoundError(f"Face plate MP4 not found: {plate_p}")
    out_p = Path(out_dir).resolve()
    scenes_dir = out_p / "scenes"
    scenes_dir.mkdir(parents=True, exist_ok=True)

    craft_dir = REPO_ROOT / "assets" / "craft"
    for js_name in ("kinearc-gl3d.js", "kinearc-captions.js", "kinearc-overlay-engine.js", "kinearc-explainer2d.js", "kinearc-camera-fx.js"):
        src = craft_dir / js_name
        if src.is_file():
            shutil.copy2(src, scenes_dir / js_name)

    info = _probe_video(plate_p)
    dur = info["duration"] or 15.0

    w_p = Path(words_json).resolve() if words_json else (out_p / "audio" / "words.json")
    words = json.loads(w_p.read_text(encoding="utf-8-sig")).get("words", []) if w_p.is_file() else []
    captions = storyboard_compiler.group_caption_chunks(words, max_words=3, max_chars=22)

    cards: list[dict[str, Any]] = []
    if cards_json and Path(cards_json).is_file():
        cards = json.loads(Path(cards_json).read_text(encoding="utf-8-sig"))

    timeline = {
        "title": hook_title or "kinearc Face Hybrid",
        "mode": mode,
        "theme": "clean-cinema" if mode == "clipper" else "noir-documentary",
        "caption_style": "editorial-clean",
        "show_header": False,
        "caption_y": 1440,
        "caption_size": 56,
        "duration": dur,
        "hook_title": hook_title,
        "cards": cards,
        "captions": captions,
        "beats": [{"id": "main", "start": 0.0, "end": dur, "overlays": []}],
    }
    tl_p = out_p / "timeline.json"
    tl_p.write_text(json.dumps(timeline, indent=2, ensure_ascii=False), encoding="utf-8")

    scene_html = scenes_dir / "face_hybrid_overlay.html"
    scene_html.write_text(
        """<!doctype html>
<html lang="id"><head><meta charset="utf-8" />
<style>html,body{margin:0;padding:0;width:100%;height:100%;overflow:hidden;background:transparent;}
canvas{position:fixed;inset:0;width:100vw;height:100vh;display:block;}</style></head>
<body><canvas id="hud"></canvas><script type="module">
import { clamp01, easeOutCubic, smoothstep, springProgress } from "./kinearc-gl3d.js";
import { drawKineticCaptions, SAFE_9_16 } from "./kinearc-captions.js";
import { drawMacWindow, drawEditorialPaperBg } from "./kinearc-explainer2d.js";

const q = new URLSearchParams(location.search);
const S = parseFloat(q.get("scale") || "1") || 1;
const W = 1080, H = 1920;
const c = document.getElementById("hud"); c.width = W * S; c.height = H * S;
const ctx = c.getContext("2d");
const only = q.get("only");
const shows = (id) => !only || only === id;
const cardId = (card, i) => card.id || `card-${i + 1}`;
const CAPTIONS = { fontSize: 56, activeColor: "#fde047", emphasisColor: "#fb7185" };
let tl = { duration: 15, captions: [], cards: [], mode: "hybrid", hook_title: "" };

const seek = (t) => {
  ctx.setTransform(S, 0, 0, S, 0, 0);
  ctx.clearRect(0, 0, W, H);

  // Subtle bottom gradient only for clean caption legibility over real talking-head footage
  if (shows("shade")) {
    const gBot = ctx.createLinearGradient(0, H - 560, 0, H);
    gBot.addColorStop(0, "rgba(0,0,0,0)");
    gBot.addColorStop(1, "rgba(0,0,0,0.58)");
    ctx.fillStyle = gBot;
    ctx.fillRect(0, H - 560, W, 560);
  }

  // Opening 2.8s clean editorial hook headline (zero chunky yellow pill unless requested)
  if (shows("hook") && tl.hook_title && t <= 3.0) {
    const p = smoothstep(0.0, 0.25, t) * (1 - smoothstep(2.45, 2.95, t));
    if (p > 0.01) {
      ctx.save();
      ctx.globalAlpha = p;
      ctx.translate(SAFE_9_16.cx, 330 + (1 - easeOutCubic(clamp01(t / 0.3))) * 18);
      ctx.shadowColor = "rgba(0,0,0,0.82)"; ctx.shadowBlur = 22; ctx.shadowOffsetY = 4;
      ctx.font = "900 54px 'Segoe UI', 'Helvetica Neue', system-ui, sans-serif";
      ctx.fillStyle = "#ffffff"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
      ctx.fillText(tl.hook_title, 0, 0, 820);
      ctx.restore();
    }
  }

  // Hybrid floating coded UI windows / full-screen coded animation cutaways
  for (const [i, card] of (tl.cards || []).entries()) {
    if (!shows(cardId(card, i))) continue;
    const s = Number(card.start ?? 0), e = Number(card.end ?? s + 3.0);
    if (t < s || t > e + 0.3) continue;
    const p = smoothstep(s, s + 0.35, t) * (1 - smoothstep(e - 0.15, e + 0.25, t));
    if (p <= 0.01) continue;
    if (card.fullscreen) {
      ctx.save();
      ctx.globalAlpha = p;
      drawEditorialPaperBg(ctx, W, H, { dark: Boolean(card.dark) });
      drawMacWindow(ctx, { x: 100, y: 420, w: 880, h: 680, title: card.title || "CODE DEMO", lines: card.lines || [], accent: card.accent || "#ea580c", progress: p, dark: Boolean(card.dark) });
      ctx.restore();
    } else {
      const pop = springProgress(t - s, { duration: 0.38, damping: 15, stiffness: 240 });
      ctx.save();
      ctx.globalAlpha = p;
      ctx.translate(card.x ?? 110, (card.y ?? 320) + (1 - pop) * 26);
      drawMacWindow(ctx, { x: 0, y: 0, w: card.w ?? 820, h: card.h ?? 360, title: card.title || "KEY POINT", lines: card.lines || [], accent: card.accent || "#0ea5e9", progress: pop, dark: Boolean(card.dark) });
      ctx.restore();
    }
  }

  // Clean anti-pill editorial captions (minimal polish)
  if (shows("captions")) {
    drawKineticCaptions(ctx, tl.captions || [], t, { ...CAPTIONS, y: tl.caption_y ?? 1440, fontSize: tl.caption_size ?? CAPTIONS.fontSize, style: "editorial-clean" });
  }
};

// The separate pieces for `kinearc layers`, bottom first
const listLayers = () => [
  { id: "shade", start: 0, end: tl.duration, still: true, data: 1 },
  ...(tl.hook_title ? [{ id: "hook", start: 0, end: Math.min(3, tl.duration), data: tl.hook_title }] : []),
  ...(tl.cards || []).map((card, i) => {
    const start = Number(card.start ?? 0);
    return { id: cardId(card, i), start, end: Number(card.end ?? start + 3) + 0.3, data: card };
  }),
  ...((tl.captions || []).length ? [{
    id: "captions", start: 0, end: tl.duration, data: [tl.captions, tl.caption_y, tl.caption_size],
  }] : []),
];

const ready = Promise.all([
  document.fonts.ready,
  fetch("../timeline.json").then((r) => r.json()).then((d) => { tl = d; }),
]).then(() => {
  window.TOTAL = tl.duration || 15;
  window.kinearc.totalDuration = window.TOTAL;
  window.kinearc.layers = listLayers();
  seek(parseFloat(q.get("t") || "0") || 0);
});
window.TOTAL = 15; window.ready = ready; window.renderAt = seek;
window.kinearc = { totalDuration: 15, ready, seek };
</script></body></html>""",
        encoding="utf-8",
    )

    vo_p = Path(voice_wav).resolve() if voice_wav else (out_p / "audio" / "voice.wav")
    audio_block: dict[str, Any] = {
        "voice": str(vo_p) if vo_p.is_file() else None,
        "keep_video_audio": not vo_p.is_file(),
        "voice_vol": 1.05,
        "bgm_vol": 0.18,
        "fade_out": 1.0,
        "loudnorm": True,
        "voice_polish": True,
        "sfx_duck": True,
    }
    if bgm_wav and Path(bgm_wav).is_file():
        audio_block["bgm"] = str(Path(bgm_wav).resolve())

    proj = {
        "fps": 60,
        "width": 1080,
        "height": 1920,
        "scenes": [{"path": "scenes/face_hybrid_overlay.html", "duration": dur, "plate": str(plate_p)}],
        "audio": audio_block,
    }
    proj_p = out_p / "kinearc.project.json"
    proj_p.write_text(json.dumps(proj, indent=2, ensure_ascii=False), encoding="utf-8")
    return {"ok": True, "mode": mode, "project": str(proj_p), "timeline": str(tl_p), "scene": str(scene_html), "duration": dur}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="face_hybrid_forge.py", description="Talking-head Clipper & Hybrid Face+Coded Animation toolkit for kinearc.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_p = sub.add_parser("prepare", help="Normalize talking-head MP4 to 9:16, trim dead pauses naturally, and align words.json.")
    p_p.add_argument("--video", required=True)
    p_p.add_argument("--out-dir", required=True)
    p_p.add_argument("--lang", default="id")
    p_p.add_argument("--no-trim", action="store_true")
    p_p.add_argument("--min-silence", type=float, default=0.72)
    p_p.add_argument("--pad", type=float, default=0.14)
    p_p.add_argument("--whisper-model", default="small")
    p_p.add_argument("--skip-align", action="store_true")

    p_c = sub.add_parser("compose", help="Build kinearc.project.json + overlay scene for Clipper or Hybrid Face+Coded mode.")
    p_c.add_argument("--plate", required=True)
    p_c.add_argument("--out-dir", required=True)
    p_c.add_argument("--mode", choices=("clipper", "hybrid"), default="hybrid")
    p_c.add_argument("--words", help="Optional words.json path")
    p_c.add_argument("--voice-wav", help="Optional voice.wav path")
    p_c.add_argument("--bgm", help="Optional BGM WAV path (e.g. from `kinearc bgm`)")
    p_c.add_argument("--hook", default="", help="Optional opening 2.8s hook title")
    p_c.add_argument("--cards", help="Optional JSON array of floating/fullscreen coded UI cards")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "prepare":
        res = prepare_talking_head(
            args.video,
            args.out_dir,
            lang=args.lang,
            trim_pauses=not args.no_trim,
            min_silence=args.min_silence,
            pad_sec=args.pad,
            whisper_model=args.whisper_model,
            skip_align=args.skip_align,
        )
    elif args.command == "compose":
        res = compose_face_project(
            args.plate,
            args.out_dir,
            mode=args.mode,
            words_json=args.words,
            voice_wav=args.voice_wav,
            bgm_wav=args.bgm,
            hook_title=args.hook,
            cards_json=args.cards,
        )
    else:
        return 1
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
