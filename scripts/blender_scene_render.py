#!/usr/bin/env python3
"""
blender_scene_render.py — Deterministic Headless Blender (bpy 4.2 OPTIX / EEVEE) Runner for kinearc.

Executes a scene Python script inside the shared local AI `.venv_ai` (`bpy`) or desktop `blender`
under `ai_bridge.gpu_slot_lock`, renders stills or an image sequence driven by `timeline.json`,
and encodes a clean H.264 MP4 via FFmpeg.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import ai_bridge  # noqa: E402


def render_blender_scene(
    scene_script: str | Path,
    *,
    timeline_json: str | Path | None = None,
    out_mp4: str | Path | None = None,
    stills_dir: str | Path | None = None,
    still_times: str | None = None,
    export_glb: str | Path | None = None,
    width: int = 1080,
    height: int = 1920,
    fps: int = 60,
    render_fps: int | None = None,
    samples: int = 24,
    engine: str = "CYCLES",
    eevee: bool = False,
    device: str = "auto",
    draft: bool = False,
    crf: int = 16,
    timeout_sec: float = 900.0,
) -> dict[str, Any]:
    runner = ai_bridge.find_blender_runner()
    if not runner:
        raise RuntimeError("No headless `bpy` or desktop `blender` runner found.")

    script_p = Path(scene_script).resolve()
    if not script_p.is_file():
        raise FileNotFoundError(f"Blender scene script not found: {script_p}")

    if eevee:
        engine = "BLENDER_EEVEE_NEXT"
        samples = min(int(samples), 16)
    if draft:
        width = max(2, (int(round(width * 0.5)) // 2) * 2)
        height = max(2, (int(round(height * 0.5)) // 2) * 2)
        eff_render_fps = min(int(render_fps or 15), 15)
        fps = min(int(fps), 30)
        samples = min(int(samples), 4)
        crf = max(int(crf), 22)
    else:
        eff_render_fps = int(render_fps or fps)
    gpu = ai_bridge.detect_gpu()
    use_gpu = (
        engine.upper() == "CYCLES"
        and device != "cpu"
        and gpu["has_nvidia_gpu"]
        and gpu["free_vram_mb"] >= 2200
    )
    eff_device = "GPU" if use_gpu else "CPU"

    with tempfile.TemporaryDirectory(prefix="kinearc_bpy_") as tmp_str:
        frames_dir = Path(stills_dir).resolve() if stills_dir else (Path(tmp_str) / "frames")
        frames_dir.mkdir(parents=True, exist_ok=True)

        cfg = {
            "timeline_json": str(Path(timeline_json).resolve()) if timeline_json else None,
            "frames_dir": str(frames_dir),
            "still_times": [float(x) for x in still_times.split(",") if x.strip()] if still_times else None,
            "export_glb": str(Path(export_glb).resolve()) if export_glb else None,
            "width": int(width),
            "height": int(height),
            "fps": eff_render_fps,
            "samples": int(samples),
            "engine": engine.upper(),
            "device": eff_device,
        }
        cfg_path = Path(tmp_str) / "render_cfg.json"
        cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")

        if runner["kind"] == "blender_cli":
            cmd = [runner["executable"], "--background", "--python", str(script_p), "--", str(cfg_path)]
        else:
            cmd = [runner["executable"], str(script_p), str(cfg_path)]

        if use_gpu:
            res = ai_bridge.run_isolated_gpu_job(
                cmd,
                min_free_vram_mb=2000,
                cwd=script_p.parent,
                timeout_sec=timeout_sec,
            )
        else:
            res = subprocess.run(
                cmd,
                cwd=str(script_p.parent),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout_sec,
                env=ai_bridge.ai_subprocess_env(),
            )
        if res.returncode != 0:
            raise RuntimeError(
                f"Blender render failed (rc={res.returncode}):\nSTDOUT: {res.stdout[-500:]}\nSTDERR: {res.stderr[-800:]}"
            )

        pngs = sorted(frames_dir.glob("*.png"))
        result: dict[str, Any] = {
            "ok": True,
            "runner": runner["kind"],
            "engine": engine.upper(),
            "frames_rendered": len(pngs),
            "frames_dir": str(frames_dir) if stills_dir else None,
        }
        if export_glb and Path(export_glb).is_file():
            result["export_glb"] = str(Path(export_glb).resolve())

        if out_mp4 and not still_times:
            if not pngs:
                raise RuntimeError("Blender scene produced zero PNG frames.")
            out_p = Path(out_mp4).resolve()
            out_p.parent.mkdir(parents=True, exist_ok=True)
            vf_parts: list[str] = []
            if eff_render_fps != fps:
                vf_parts.append(f"fps={fps}")
            ff_cmd = [
                "ffmpeg",
                "-y",
                "-framerate",
                str(eff_render_fps),
                "-i",
                str(frames_dir / "frame_%05d.png"),
                *(["-vf", ",".join(vf_parts)] if vf_parts else []),
                "-r",
                str(fps),
                "-c:v",
                "libx264",
                "-crf",
                str(crf),
                "-pix_fmt",
                "yuv420p",
                "-preset",
                "medium",
                "-movflags",
                "+faststart",
                str(out_p),
            ]
            subprocess.run(ff_cmd, check=True, capture_output=True)
            result["out_mp4"] = str(out_p)
            result["fps"] = fps
            result["render_fps"] = eff_render_fps

        return result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="blender_scene_render.py", description="Render deterministic Blender 4.2 OPTIX/EEVEE scenes for kinearc.")
    parser.add_argument("--script", required=True, help="Path to bpy scene script accepting render_cfg.json")
    parser.add_argument("--timeline", help="Path to compiled timeline.json")
    parser.add_argument("--out", help="Output H.264 MP4 path")
    parser.add_argument("--stills-dir", help="Optional folder to save still PNGs")
    parser.add_argument("--still-times", help="Comma-separated timestamps (seconds) for fast still previews")
    parser.add_argument("--export-glb", help="Optional path for the scene script to export a .glb hero asset")
    parser.add_argument("--width", type=int, default=1080)
    parser.add_argument("--height", type=int, default=1920)
    parser.add_argument("--fps", type=int, default=60, help="Output MP4 FPS (default 60)")
    parser.add_argument("--render-fps", type=int, default=None, help="Optional Blender render FPS (defaults to --fps)")
    parser.add_argument("--samples", type=int, default=24, help="Cycles samples per frame (default 24)")
    parser.add_argument("--engine", choices=("CYCLES", "BLENDER_EEVEE_NEXT"), default="CYCLES")
    parser.add_argument("--eevee", action="store_true", help="Fast Blender 4.2 EEVEE Next real-time raytraced render (~5-10x faster than Cycles)")
    parser.add_argument("--device", choices=("auto", "gpu", "cpu"), default="auto")
    parser.add_argument("--draft", action="store_true", help="Fast 540x960 @ 15fps 4-sample preview mode (~3-5x faster)")
    parser.add_argument("--crf", type=int, default=16)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    res = render_blender_scene(
        args.script,
        timeline_json=args.timeline,
        out_mp4=args.out,
        stills_dir=args.stills_dir,
        still_times=args.still_times,
        export_glb=args.export_glb,
        width=args.width,
        height=args.height,
        fps=args.fps,
        render_fps=args.render_fps,
        samples=args.samples,
        engine=args.engine,
        eevee=args.eevee,
        device=args.device,
        draft=args.draft,
        crf=args.crf,
    )
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
