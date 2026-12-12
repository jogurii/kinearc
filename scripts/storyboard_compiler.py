#!/usr/bin/env python3
"""
storyboard_compiler.py — Voice-First Viral Shorts Storyboard Compiler for kinearc.

Takes a structured `storyboard.json` + `words.json` (or generates narration via `voice_engine.py`)
and compiles:
  1. `captions.json` — 2-4 word viral karaoke chunks with per-word timestamps & emphasis flags
  2. `cues.json` — beat-boundary & keyword-triggered SFX cues locked to spoken milliseconds
  3. `timeline.json` — merged beat/caption/callout/keyword timeline for HTML & Blender scenes
  4. `kinearc.project.json` — time-locked project manifest ready for `kinearc_cli.py render`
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

import voice_engine  # noqa: E402


def _norm_tok(s: str) -> str:
    return "".join(ch for ch in str(s).lower() if ch.isalnum())


def group_caption_chunks(
    words: list[dict[str, Any]],
    *,
    max_words: int = 3,
    max_chars: int = 20,
    max_gap_sec: float = 0.45,
) -> list[dict[str, Any]]:
    """Group word-level timestamps into punchy 2-4 word short-form caption phrases."""
    chunks: list[dict[str, Any]] = []
    cur: list[dict[str, Any]] = []
    cur_chars = 0

    def _flush() -> None:
        nonlocal cur, cur_chars
        if not cur:
            return
        chunks.append(
            {
                "beat_id": cur[0].get("beat_id", "main"),
                "start": cur[0]["start"],
                "end": cur[-1]["end"],
                "text": " ".join(w["word"] for w in cur),
                "words": cur,
            }
        )
        cur = []
        cur_chars = 0

    for w in words:
        tok = str(w.get("word", "")).strip()
        if not tok:
            continue
        if cur:
            prev = cur[-1]
            same_beat = prev.get("beat_id") == w.get("beat_id")
            gap = float(w["start"]) - float(prev["end"])
            prev_punct = prev["word"].endswith((".", "!", "?", ":", ";", "—"))
            too_long = len(cur) >= max_words or (cur_chars + len(tok) + 1) > max_chars
            if (not same_beat) or gap > max_gap_sec or prev_punct or too_long:
                _flush()
        cur.append(w)
        cur_chars += len(tok) + (1 if len(cur) > 1 else 0)
    _flush()
    return chunks


def _resolve_sfx_ref(raw_ref: str, project_dir: Path) -> str:
    p = Path(raw_ref)
    if p.is_absolute() and p.is_file():
        return str(p)
    rel = (project_dir / raw_ref).resolve()
    if rel.is_file():
        return str(rel)
    bundled = (REPO_ROOT / "assets" / "sfx" / raw_ref).resolve()
    if bundled.is_file():
        return str(bundled)
    return raw_ref


def find_keyword_time(words: list[dict[str, Any]], keyword: str, beat_id: str | None = None) -> float | None:
    target = _norm_tok(keyword)
    if not target:
        return None
    pool = [w for w in words if (beat_id is None or w.get("beat_id") == beat_id)]
    for w in pool:
        nt = _norm_tok(w.get("word", ""))
        if nt == target or target in nt:
            return float(w["start"])
    if beat_id is not None:
        return find_keyword_time(words, keyword, beat_id=None)
    return None


def compile_storyboard(
    spec_path: str | Path,
    out_dir: str | Path,
    *,
    words_json: str | Path | None = None,
    voice_wav: str | Path | None = None,
    synth_if_missing: bool = True,
    voice_override: str | None = None,
    engine: str = "edge",
) -> dict[str, Any]:
    spec_p = Path(spec_path).resolve()
    out_p = Path(out_dir).resolve()
    out_p.mkdir(parents=True, exist_ok=True)
    spec = json.loads(spec_p.read_text(encoding="utf-8"))

    beats_spec = spec.get("beats") or []
    if not isinstance(beats_spec, list) or not beats_spec:
        raise ValueError("storyboard.json must contain a non-empty `beats` array.")

    audio_dir = out_p / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    vo_path = Path(voice_wav).resolve() if voice_wav else (audio_dir / "voice.wav")
    w_path = Path(words_json).resolve() if words_json else (audio_dir / "words.json")

    if not w_path.is_file():
        if not synth_if_missing:
            raise FileNotFoundError(f"words.json not found: {w_path}")
        voice_engine.synthesize_beats(
            beats_spec,
            vo_path,
            w_path,
            voice=voice_override or spec.get("voice") or "id-male",
            engine=engine,
            rate=str(spec.get("rate", "-1%")),
            pitch=str(spec.get("pitch", "+0Hz")),
            gap_sec=float(spec.get("beat_gap", 0.34)),
            tail_pad_sec=float(spec.get("tail_pad", 0.45)),
            speed=float(spec["speed"]) if spec.get("speed") is not None else None,
        )

    wdata = json.loads(w_path.read_text(encoding="utf-8"))
    words = wdata.get("words", [])
    timed_beats = wdata.get("beats", [])
    total_dur = float(wdata.get("duration") or (timed_beats[-1]["end"] if timed_beats else 10.0))

    # Map beat_id -> timed info
    timed_map = {str(b["id"]): b for b in timed_beats}
    warnings: list[str] = []
    if timed_beats and float(timed_beats[0]["duration"]) > 3.4:
        warnings.append(
            f"Hook beat '{timed_beats[0]['id']}' is {timed_beats[0]['duration']:.2f}s (>3.4s). "
            "Tighter 1.5-3.0s hooks generally retain higher short-form watch time."
        )

    captions = group_caption_chunks(
        words,
        max_words=int(spec.get("caption_max_words", 3)),
        max_chars=int(spec.get("caption_max_chars", 20)),
    )
    caps_path = out_p / "captions.json"
    caps_path.write_text(json.dumps(captions, indent=2, ensure_ascii=False), encoding="utf-8")

    # Build word-anchored + beat-boundary SFX cues
    cues: list[dict[str, Any]] = []
    merged_beats: list[dict[str, Any]] = []
    keyword_events: dict[str, float] = {}

    for idx, bspec in enumerate(beats_spec):
        bid = str(bspec.get("id") or f"beat_{idx + 1:02d}")
        tb = timed_map.get(bid)
        if not tb:
            continue
        bstart = float(tb["start"])
        bend = float(tb["end"])
        entry = {
            **bspec,
            "id": bid,
            "start": round(bstart, 4),
            "end": round(bend, 4),
            "duration": round(bend - bstart, 4),
        }

        # Beat entry SFX (kept politely below hero narration by default)
        beat_sfx = bspec.get("sfx")
        if isinstance(beat_sfx, str) and beat_sfx.strip():
            cues.append(
                {
                    "file": _resolve_sfx_ref(beat_sfx.strip(), spec_p.parent),
                    "time": round(max(0.0, bstart - 0.03), 4),
                    "volume": float(bspec.get("sfx_vol", 0.32)),
                }
            )
        elif isinstance(beat_sfx, dict) and beat_sfx.get("file"):
            cues.append(
                {
                    "file": _resolve_sfx_ref(str(beat_sfx["file"]), spec_p.parent),
                    "time": round(max(0.0, bstart + float(beat_sfx.get("offset", -0.03))), 4),
                    "volume": float(beat_sfx.get("volume", 0.35)),
                    **({k: beat_sfx[k] for k in ("pan", "pitch", "room", "tilt_db", "cutoff_hz", "sub_boost") if k in beat_sfx}),
                }
            )

        # Spoken keyword SFX + visual event anchors
        kw_times: dict[str, float] = {}
        for kw in bspec.get("keyword_sfx") or []:
            kw_word = str(kw.get("word") or "").strip()
            t_hit = find_keyword_time(words, kw_word, beat_id=bid)
            if t_hit is None:
                t_hit = bstart + (bend - bstart) * 0.5
                warnings.append(f"Keyword {kw_word!r} not found in beat '{bid}'; anchored to beat midpoint {t_hit:.2f}s.")
            event_key = str(kw.get("event") or kw_word)
            kw_times[event_key] = round(t_hit, 4)
            keyword_events[event_key] = round(t_hit, 4)
            if kw.get("file"):
                cues.append(
                    {
                        "file": _resolve_sfx_ref(str(kw["file"]), spec_p.parent),
                        "time": round(max(0.0, t_hit + float(kw.get("offset", -0.02))), 4),
                        "volume": float(kw.get("volume", 0.40)),
                        **({k: kw[k] for k in ("pan", "pitch", "room", "tilt_db", "cutoff_hz", "sub_boost") if k in kw}),
                    }
                )
        if kw_times:
            entry["keyword_times"] = kw_times
        merged_beats.append(entry)

    # Auto word-level SFX impact sync on `*emphasis*` words (spaced >= 0.45s, subtle accent)
    if spec.get("auto_word_sfx", True):
        default_hit = _resolve_sfx_ref(str(spec.get("word_sfx_file") or "click_soft.wav"), spec_p.parent)
        if Path(default_hit).is_file():
            existing_times = [float(c["time"]) for c in cues]
            for w in words:
                if not w.get("emphasis"):
                    continue
                tw = max(0.0, float(w.get("start", 0.0)) - 0.015)
                if any(abs(tw - et) < 0.45 for et in existing_times):
                    continue
                cues.append(
                    {
                        "file": default_hit,
                        "time": round(tw, 4),
                        "volume": float(spec.get("word_sfx_vol", 0.18)),
                        "room": 0.06,
                    }
                )
                existing_times.append(tw)

    cues.sort(key=lambda c: float(c["time"]))
    cues_path = audio_dir / "cues.json"
    cues_path.write_text(json.dumps(cues, indent=2, ensure_ascii=False), encoding="utf-8")

    # Auto-extract 60fps lip-sync voice envelope if voice.wav is present
    envelope_path: Path | None = None
    if vo_path.is_file():
        envelope_path = audio_dir / "voice_envelope.json"
        try:
            voice_engine.extract_voice_envelope(
                vo_path,
                words_json=w_path,
                out_json=envelope_path,
                fps=int(spec.get("fps", 60)),
            )
        except Exception:
            envelope_path = None

    timeline = {
        "title": spec.get("title", "kinearc Short"),
        "theme": spec.get("theme", "tohid-editorial"),
        "theme_overrides": spec.get("theme_overrides", {}),
        "show_header": spec.get("show_header", True),
        "caption_style": spec.get("caption_style", "editorial-clean"),
        "caption_y": spec.get("caption_y", 1375),
        "caption_size": spec.get("caption_size", 62),
        "character": spec.get("character"),
        "camera_fx": spec.get("camera_fx"),
        "language": wdata.get("language", "id"),
        "voice": wdata.get("voice"),
        "fps": int(spec.get("fps", 60)),
        "width": int(spec.get("width", 1080)),
        "height": int(spec.get("height", 1920)),
        "duration": round(total_dur, 4),
        "safe_zone": {"x0": 72, "x1": 930, "y0": 220, "y1": 1560},
        "beats": merged_beats,
        "keyword_events": keyword_events,
        "captions": captions,
        "words": words,
    }
    timeline_path = out_p / "timeline.json"
    timeline_path.write_text(json.dumps(timeline, indent=2, ensure_ascii=False), encoding="utf-8")

    # Optionally emit a ready kinearc.project.json when `scene` is declared in spec
    project_path = None
    if spec.get("scene"):
        scene_entry: dict[str, Any] = {
            "path": str(spec["scene"]),
            "duration": round(total_dur, 4),
        }
        if spec.get("plate"):
            scene_entry["plate"] = str(spec["plate"])
        audio_block: dict[str, Any] = {
            "voice": str(vo_path.relative_to(out_p).as_posix()) if vo_path.is_relative_to(out_p) else str(vo_path),
            "sfx": str(cues_path.relative_to(out_p).as_posix()),
            "voice_vol": float(spec.get("voice_vol", 1.0)),
            "bgm_vol": float(spec.get("bgm_vol", 0.20)),
            "fade_out": float(spec.get("fade_out", 0.8)),
            "loudnorm": bool(spec.get("loudnorm", True)),
            "voice_polish": bool(spec.get("voice_polish", True)),
            "sfx_duck": bool(spec.get("sfx_duck", True)),
        }
        if spec.get("sfx_vol") is not None:
            audio_block["sfx_vol"] = float(spec["sfx_vol"])
        if spec.get("bgm"):
            audio_block["bgm"] = str(spec["bgm"])
        proj = {
            "fps": int(spec.get("fps", 60)),
            "width": int(spec.get("width", 1080)),
            "height": int(spec.get("height", 1920)),
            "scenes": [scene_entry],
            "audio": audio_block,
        }
        project_path = out_p / "kinearc.project.json"
        project_path.write_text(json.dumps(proj, indent=2, ensure_ascii=False), encoding="utf-8")

    return {
        "ok": True,
        "duration": round(total_dur, 4),
        "timeline": str(timeline_path),
        "captions": str(caps_path),
        "cues": str(cues_path),
        "project": str(project_path) if project_path else None,
        "cue_count": len(cues),
        "caption_chunks": len(captions),
        "keyword_events": keyword_events,
        "warnings": warnings,
    }


def dub_on_existing_plate(
    spec_path: str | Path,
    plate_mp4: str | Path,
    out_dir: str | Path,
    *,
    voice_override: str | None = None,
    engine: str = "edge",
    ref_audio: str | None = None,
    ref_text: str | None = None,
    render_out: str | Path | None = None,
    crf: int = 17,
) -> dict[str, Any]:
    """
    1-click multi-language auto-dubbing on an existing 3D plate (zero Blender re-render!):
      1. Synthesizes dubbed narration & word timestamps (`voice.wav` + `words.json`).
      2. Smoothly time-matches the existing 3D `plate_mp4` to the new voice duration (`setpts`).
      3. Compiles dubbed `timeline.json`, `captions.json`, `cues.json`, and `kinearc.project.json`
         using the reusable `universal_overlay.html` engine.
      4. Optionally renders the finished dubbed Hybrid C MP4 immediately when `render_out` is given.
    """
    spec_p = Path(spec_path).resolve()
    plate_p = Path(plate_mp4).resolve()
    if not plate_p.is_file():
        raise FileNotFoundError(f"3D plate MP4 not found: {plate_p}")
    out_p = Path(out_dir).resolve()
    out_p.mkdir(parents=True, exist_ok=True)
    spec = json.loads(spec_p.read_text(encoding="utf-8-sig"))

    # Copy reusable universal overlay + craft modules so dub_dir is 100% self-contained
    scenes_dir = out_p / "scenes"
    scenes_dir.mkdir(parents=True, exist_ok=True)
    craft_dir = REPO_ROOT / "assets" / "craft"
    for js_name in ("kinearc-gl3d.js", "kinearc-captions.js", "kinearc-overlay-engine.js", "kinearc-character.js", "kinearc-camera-fx.js"):
        src_js = craft_dir / js_name
        if src_js.is_file():
            shutil.copy2(src_js, scenes_dir / js_name)
    overlay_html = scenes_dir / "universal_overlay.html"
    if not overlay_html.is_file():
        overlay_html.write_text(
            """<!doctype html><html lang="en"><head><meta charset="utf-8" />
<style>html,body{margin:0;padding:0;width:100%;height:100%;overflow:hidden;background:transparent;}
canvas{position:fixed;inset:0;width:100vw;height:100vh;display:block;}</style></head>
<body><canvas id="hud"></canvas><script type="module">
import { renderUniversalOverlay } from "./kinearc-overlay-engine.js";
const q = new URLSearchParams(location.search);
const S = parseFloat(q.get("scale") || "1") || 1;
const IS_TRANSPARENT = q.get("transparent") === "1";
const W = 1080, H = 1920;
const c = document.getElementById("hud"); c.width = W * S; c.height = H * S;
const ctx = c.getContext("2d");
let timeline = { duration: 15, beats: [], captions: [], keyword_events: {} }, anchors = null, envelope = null;
const seek = (t) => { ctx.setTransform(S,0,0,S,0,0); renderUniversalOverlay(ctx, { W, H, t, timeline, anchors, envelope, transparent: IS_TRANSPARENT }); };
const ready = Promise.all([
  document.fonts.ready,
  fetch("../timeline.json").then(r=>r.json()).then(d=>{ timeline = d; }),
  fetch("../anchors_2d.json").then(r=>r.ok?r.json():null).then(a=>{ anchors = a; }).catch(()=>null),
  fetch("../audio/voice_envelope.json").then(r=>r.ok?r.json():null).then(e=>{ envelope = e; }).catch(()=>null),
]).then(() => { window.TOTAL = timeline.duration || 15; window.kinearc.totalDuration = window.TOTAL; seek(parseFloat(q.get("t") || "0") || 0); });
window.TOTAL = 15; window.ready = ready; window.renderAt = seek; window.kinearc = { totalDuration: 15, ready, seek };
</script></body></html>""",
            encoding="utf-8",
        )

    # 1. Synthesize dubbed voiceover
    audio_dir = out_p / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    vo_path = audio_dir / "voice.wav"
    w_path = audio_dir / "words.json"
    voice_engine.synthesize_beats(
        spec.get("beats") or [],
        vo_path,
        w_path,
        voice=voice_override or spec.get("voice") or "en-male",
        engine=engine,
        rate=str(spec.get("rate", "+6%")),
        pitch=str(spec.get("pitch", "+0Hz")),
        gap_sec=float(spec.get("beat_gap", 0.10)),
        tail_pad_sec=float(spec.get("tail_pad", 0.35)),
        ref_audio=ref_audio,
        ref_text=ref_text,
    )
    dub_dur = float(json.loads(w_path.read_text(encoding="utf-8"))["duration"])

    # 2. Time-match existing 3D plate cleanly to dubbed narration duration
    plate_dur_raw = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(plate_p)],
        text=True,
    ).strip()
    plate_dur = float(plate_dur_raw) if plate_dur_raw else dub_dur
    fps = int(spec.get("fps", 60))
    synced_plate = out_p / "plate_dub_synced.mp4"
    if abs(dub_dur - plate_dur) > 0.15 and plate_dur > 0.5:
        ratio = dub_dur / plate_dur
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-i",
                str(plate_p),
                "-vf",
                f"setpts={ratio:.6f}*PTS,fps={fps}",
                "-an",
                "-c:v",
                "libx264",
                "-crf",
                "16",
                "-pix_fmt",
                "yuv420p",
                "-preset",
                "medium",
                "-movflags",
                "+faststart",
                str(synced_plate),
            ],
            check=True,
        )
    else:
        shutil.copy2(plate_p, synced_plate)

    # 3. Compile dubbed timeline, captions, cues & project manifest
    patched_spec = dict(spec)
    patched_spec["scene"] = "scenes/universal_overlay.html"
    patched_spec["plate"] = "plate_dub_synced.mp4"
    if spec.get("bgm"):
        bgm_cand = Path(spec["bgm"])
        if not bgm_cand.is_absolute():
            bgm_cand = (spec_p.parent / bgm_cand).resolve()
        if bgm_cand.is_file():
            patched_spec["bgm"] = str(bgm_cand)
    dub_spec_file = out_p / "storyboard_dub.json"
    dub_spec_file.write_text(json.dumps(patched_spec, indent=2, ensure_ascii=False), encoding="utf-8")

    comp = compile_storyboard(
        dub_spec_file,
        out_p,
        words_json=w_path,
        voice_wav=vo_path,
        synth_if_missing=False,
    )

    out_mp4_str = None
    if render_out and comp.get("project"):
        import kinearc_cli

        out_mp4 = Path(render_out).resolve()
        rc = kinearc_cli.main(["render", "--project", comp["project"], "--out", str(out_mp4), "--crf", str(crf)])
        if rc != 0:
            raise RuntimeError(f"Dubbed render failed with exit code {rc}")
        out_mp4_str = str(out_mp4)

    return {
        **comp,
        "plate_original_dur": round(plate_dur, 3),
        "dub_duration": round(dub_dur, 3),
        "time_stretch_ratio": round(dub_dur / max(0.1, plate_dur), 4),
        "synced_plate": str(synced_plate),
        "rendered_mp4": out_mp4_str,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="storyboard_compiler.py", description="Compile voice-first shorts storyboard into timeline, captions, cues, and project manifest.")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("compile", help="Compile storyboard.json into timeline.json, captions.json, cues.json, and kinearc.project.json.")
    p.add_argument("--spec", required=True, help="Path to storyboard.json")
    p.add_argument("--out-dir", required=True, help="Target project output directory")
    p.add_argument("--words", help="Existing words.json (skips TTS synthesis)")
    p.add_argument("--voice-wav", help="Existing voice.wav path")
    p.add_argument("--voice", help="Override voice preset/ID")
    p.add_argument("--engine", choices=("edge", "kokoro", "f5", "chatterbox"), default="edge")
    p.add_argument("--no-synth", action="store_true", help="Error instead of synthesizing if words.json is missing")

    p_d = sub.add_parser("dub", help="1-click auto-dub a translated storyboard onto an existing 3D plate (0 Blender re-render).")
    p_d.add_argument("--spec", required=True, help="Translated storyboard JSON (e.g. storyboard_en.json)")
    p_d.add_argument("--plate", required=True, help="Existing rendered 3D background plate MP4")
    p_d.add_argument("--out-dir", required=True, help="Output directory for dubbed timeline & project")
    p_d.add_argument("--voice", help="Voice preset or ID (e.g. en-male, id-male)")
    p_d.add_argument("--engine", choices=("edge", "kokoro", "f5", "chatterbox"), default="edge")
    p_d.add_argument("--ref-audio", help="Optional reference WAV for F5/Chatterbox voice cloning")
    p_d.add_argument("--ref-text", help="Optional transcript of reference WAV for F5 voice cloning")
    p_d.add_argument("--render-out", help="Optional MP4 path to render the final dubbed Hybrid video immediately")
    p_d.add_argument("--crf", type=int, default=17)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "compile":
        res = compile_storyboard(
            args.spec,
            args.out_dir,
            words_json=args.words,
            voice_wav=args.voice_wav,
            synth_if_missing=not args.no_synth,
            voice_override=args.voice,
            engine=args.engine,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0
    if args.command == "dub":
        res = dub_on_existing_plate(
            args.spec,
            args.plate,
            args.out_dir,
            voice_override=args.voice,
            engine=args.engine,
            ref_audio=args.ref_audio,
            ref_text=args.ref_text,
            render_out=args.render_out,
            crf=args.crf,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
