#!/usr/bin/env python3
"""
kinearc_cli.py — Unified CLI Wrapper, Manifest Validator & Environment Doctor for kinearc.

Provides:
  - `validate_manifest`: Pre-render validation & even-dimension scaling for `kinearc.project.json` or `.html` scenes.
  - `find_browser_executable`: Cross-platform Chrome / Edge / Chromium binary discovery.
  - `run_doctor`: Environment probe for Python (cv2/numpy), FFmpeg/FFprobe, Node.js 24+, Browser, and `engine/render.mjs`.
  - Subcommands: `doctor`, `render`, `stills`, `autocue`, plus direct passthrough to `extract`, `track`, `measure`, `verify`, `ui`, `audio`.
"""

from __future__ import annotations

import argparse
import importlib
import inspect
import json
import math
import ntpath
import os
import platform as py_platform
import posixpath
import re
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path
from typing import Any, Callable, Mapping

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(SCRIPTS_DIR)
ENGINE_RENDER = os.path.join(REPO_ROOT, "engine", "render.mjs")
MIN_NODE_MAJOR = 24

PASSTHROUGH_SCRIPTS: dict[str, tuple[str, str, str]] = {
    "extract": ("extract_full_motion.py", "extract_full_motion", "Extract full-FPS frames, trails, and scene cuts"),
    "extract-audio": ("extract_audio_style.py", "extract_audio_style", "Analyze any reference audio, slice onset stems, and remake custom SFX packs"),
    "sfx-pack": ("build_sfx_pack.py", "build_sfx_pack", "Build bundled or profile-matched organic SFX packs"),
    "track": ("track_objects.py", "track_objects", "Track optical flow, rotation, plateaus, and particles"),
    "measure": ("measure_shapes_colors.py", "measure_shapes_colors", "Measure geometry, card bop scale, and HEX colors"),
    "verify": ("verify_motion_diff.py", "verify_motion_diff", "Verify motion MAE/PSNR, jitter, blur, and loop seam"),
    "micro-audit": ("micro_audit.py", "micro_audit", "Find small per-cell content, shift and blur differences between a reference and its clone on every frame"),
    "beat-sync": ("beat_sync.py", "beat_sync", "Check that motion lands on the music hits; list weak hits, frozen frames and the loop seam"),
    "check": ("project_check.py", "project_check", "Run the final checks that belong to the project's workflow and list what was not checked"),
    "ear": ("ear_check.py", "ear_check", "Map a reference song, compare takes, build a study copy, blind ABX test, note overlap check"),
    "song": ("song_forge.py", "song_forge", "Render an original song from a score with code-made instruments, stems and hits.json"),
    "song-check": ("song_sources.py", "song_sources", "Check what every part of a song is made of before the owner listens"),
    "sfx-hybrid": ("sfx_hybrid.py", "sfx_hybrid", "Build effects from synth notes in the song's chords, dry recordings and grains"),
    "sfx-balance": ("sfx_balance.py", "sfx_balance", "Set each sound effect against the music under it and mix"),
    "ui": ("kinearc_ui.py", "kinearc_ui", "Launch the interactive dual-mode kinearc workbench UI"),
    "audio": ("audio_mix.py", "audio_mix", "Auto-ducking audio mixer & silence pause cutter"),
    "autocue": ("auto_cue.py", "auto_cue", "Auto-generate micro-timed tactile SFX cues.json from scenes or project"),
    "ai": ("ai_bridge.py", "ai_bridge", "Shared local AI bridge (status, image-to-3d .glb, Tier-2 SFX)"),
    "media": ("media_forge.py", "media_forge", "2D sticker cutouts, VFX textures, seamless audio loops & audition pages"),
    "voice": ("voice_engine.py", "voice_engine", "Free ElevenLabs-alternative TTS & word-level alignment (ID + EN)"),
    "animatic": ("animatic.py", "animatic", "Render rough moving versions of several concepts and compare them before drawing"),
    "shots": ("shot_check.py", "shot_check", "Reject a storyboard with repeated framings, one unchanged hero or a hero too thin to see"),
    "storyboard": ("storyboard_compiler.py", "storyboard_compiler", "Compile voice-first shorts storyboard into timeline, captions & cues"),
    "blender": ("blender_scene_render.py", "blender_scene_render", "Render deterministic Blender 4.2 OPTIX 3D scenes driven by timeline.json"),
    "sfx": ("sfx_suite.py", "sfx_suite", "Full SFX creation suite: local AI batch, layering, sound boards, libraries & auditioning"),
    "bgm": ("bgm_forge.py", "bgm_forge", "Copyright-free procedural mood BGM loops & AI music through local-ai-forge"),
    "cover": ("cover_forge.py", "cover_forge", "Auto-generate bold grid-safe TikTok/Shorts/Reels cover thumbnails from rendered MP4s"),
    "trend": ("trend_radar.py", "trend_radar", "Live trend scanner (ID + Global) and viral reference video DNA analyzer"),
    "grade": ("grade_forge.py", "grade_forge", "Colour grading: look JSON -> .cube LUT, FFmpeg apply, reference colour match"),
    "asset3d": ("asset3d_forge.py", "asset3d_forge", "Auto 3D .glb prop generator (procedural clay, or optional TripoSR) & WebGL2 orbit scenes"),
    "speech-check": ("speech_check.py", "speech_check", "Transcribe the finished video and fail when narration is missing or masked by music/SFX"),
    "audit": ("retention_audit.py", "retention_audit", "Pre-render retention critic & anti-AI-slop QA gate (0-100 score + fix list)"),
    "publish": ("publish_pack.py", "publish_pack", "Auto-generate TikTok, Instagram Reels & YouTube Shorts titles, captions, hashtags & pinned comment bait"),
    "face": ("face_hybrid_forge.py", "face_hybrid_forge", "Talking-head Clipper & Hybrid Face+Coded Animation pipeline"),
    "comfy": ("comfy_bridge.py", "comfy_bridge", "Local ComfyUI API bridge (status, run workflows with auto VRAM unload)"),
    "forge3d": ("forge3d_bridge.py", "forge3d_bridge", "3D model pipeline bridge (multi-view Hunyuan3D-2mv, mesh clean/paint/variant, auto-rig, brick-diorama .glb)"),
    "board": ("board_forge.py", "board_forge", "Interactive HTML Gate 2/4 option mix boards & Approved-vs-Final side-by-side review"),
    "next": ("next_step.py", "next_step", "Show the one step a project needs now with its guide, and record what the owner approved"),
    "manifest": ("manifest_forge.py", "manifest_forge", "Locked design-manifest.json manager (Consistency First single source of truth across scenes)"),
    "captions": ("align_captions.py", "align_captions", "Align clean human-edited script text to ASR word timestamps and build balanced 2-line captions"),
    "preview": ("live_preview.py", "live_preview", "Generate zero-wait interactive live preview HTML player synced to preview audio before full MP4 render"),
    "sprite-prep": ("sprite_prep.py", "sprite_prep", "Chroma-key despill, connected-component split, and head/foot anchor normalization for multi-frame sprites"),
    "catalog": ("catalog_forge.py", "catalog_forge", "Scan reusable brand/project audio, sprites, and 3D assets into CATALOG.md and interactive HTML browser"),
    "vfx-flipbook": ("vfx_flipbook.py", "vfx_flipbook", "Key black-background AI video clips into straight-alpha VFX flipbook overlays, grade by density, and audit cell borders"),
}

ARTCRAFT_APPS = ("VectorCraft", "PhotoCraft", "FigCraft", "EffectCraft", "FilmCraft", "SoundCraft")

COMMAND_GROUPS: dict[str, tuple[str, ...]] = {
    "Every video": ("doctor", "next", "manifest", "preview", "stills", "render", "layers", "board", "check"),
    "Plan and score an idea": ("trend", "shots", "animatic", "storyboard", "audit"),
    "Voice and captions": ("voice", "captions", "speech-check"),
    "Music": ("bgm", "song", "song-check", "ear", "beat-sync"),
    "Sound effects and mixing": ("sfx", "sfx-hybrid", "sfx-balance", "sfx-pack", "extract-audio", "autocue", "audio"),
    "Footage, finishing and publishing": ("face", "grade", "ui", "cover", "publish"),
    "Pictures, 3D and local AI": ("media", "sprite-prep", "vfx-flipbook", "catalog", "asset3d", "forge3d", "blender", "ai", "comfy"),
    "Copy a reference video": ("extract", "track", "measure", "verify", "micro-audit"),
}


def _require_finite_number(val: Any, name: str, *, allow_zero: bool = False) -> float:
    """Validate that a value is a non-boolean finite number (> 0 or >= 0)."""
    if isinstance(val, bool):
        raise ValueError(f"{name} must be a number, got bool {val!r}")
    try:
        num = float(val)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a finite number, got {val!r}") from exc
    if not math.isfinite(num):
        raise ValueError(f"{name} must be finite, got {val!r}")
    if allow_zero:
        if num < 0:
            raise ValueError(f"{name} must be >= 0, got {val!r}")
    elif num <= 0:
        raise ValueError(f"{name} must be > 0, got {val!r}")
    return num


def even_dimension(val: float | int) -> int:
    """Round a positive finite dimension and clamp down to an even integer >= 2."""
    num = _require_finite_number(val, "dimension", allow_zero=False)
    return max(2, (int(round(num)) // 2) * 2)


def _resolve_existing_file(raw_path: Any, base_dir: str, label: str) -> str:
    """Resolve a path relative to base_dir and verify that it exists as a regular file."""
    if not isinstance(raw_path, str) or not raw_path.strip():
        raise ValueError(f"{label} path must be a non-empty string, got {raw_path!r}")
    abs_path = os.path.abspath(raw_path) if os.path.isabs(raw_path) else os.path.abspath(os.path.join(base_dir, raw_path))
    if not os.path.isfile(abs_path):
        raise FileNotFoundError(f"{label} file not found: {abs_path}")
    return abs_path


def _parse_scene_entry(item: Any, project_dir: str) -> dict[str, Any]:
    """Parse and validate a single scene string or object from kinearc.project.json."""
    if isinstance(item, str):
        abs_scene = _resolve_existing_file(item, project_dir, "Scene")
        return {"path": abs_scene, "duration": None}

    if isinstance(item, dict):
        raw_scene = item.get("path") or item.get("file") or item.get("src") or item.get("html")
        if raw_scene is None or (isinstance(raw_scene, str) and not raw_scene.strip()):
            raise ValueError(f"Scene entry missing 'path'/'file'/'src'/'html': {item!r}")
        abs_scene = _resolve_existing_file(raw_scene, project_dir, "Scene")
        raw_dur = item.get("duration") if item.get("duration") is not None else item.get("total")
        dur_val = _require_finite_number(raw_dur, "scene duration", allow_zero=False) if raw_dur is not None else None
        out_entry: dict[str, Any] = {"path": abs_scene, "duration": dur_val}
        raw_plate = item.get("plate")
        if raw_plate is not None and (not isinstance(raw_plate, str) or raw_plate.strip()):
            out_entry["plate"] = _resolve_existing_file(raw_plate, project_dir, "Scene plate")
        return out_entry

    raise ValueError(f"Scene entry must be a path string or object, got {type(item).__name__}")


def _parse_optional_track(audio_cfg: dict[str, Any], keys: tuple[str, str], project_dir: str, label: str) -> str | None:
    """Resolve an optional audio file path from preferred/alias keys, verifying existence."""
    raw_val = None
    for k in keys:
        if k in audio_cfg and audio_cfg[k] is not None:
            candidate = audio_cfg[k]
            if not isinstance(candidate, str):
                raise ValueError(f"Audio '{keys[0]}' must be a path string or null, got {candidate!r}")
            if not candidate.strip():
                continue
            raw_val = candidate
            break
    if raw_val is None:
        return None
    return _resolve_existing_file(raw_val, project_dir, label)


def _parse_audio_config(raw_audio: Any, project_dir: str) -> dict[str, Any] | None:
    """Normalize optional `audio` manifest block using audio_mix.py defaults."""
    if raw_audio is None:
        return None
    if not isinstance(raw_audio, dict):
        raise ValueError(f"Project manifest 'audio' must be an object or null, got {type(raw_audio).__name__}")
    if not raw_audio:
        return None

    voice_path = _parse_optional_track(raw_audio, ("voice", "voice_path"), project_dir, "Audio voice")
    bgm_path = _parse_optional_track(raw_audio, ("bgm", "bgm_path"), project_dir, "Audio bgm")
    sfx_path = _parse_optional_track(raw_audio, ("sfx", "sfx_path"), project_dir, "Audio sfx")

    raw_keep = raw_audio.get("keep_video_audio", False)
    if raw_keep is None:
        raw_keep = False
    if not isinstance(raw_keep, bool):
        raise ValueError(f"Audio 'keep_video_audio' must be a boolean, got {raw_keep!r}")

    if voice_path is None and bgm_path is None and sfx_path is None and not raw_keep:
        return None

    voice_vol = _require_finite_number(raw_audio.get("voice_vol", 1.0) if raw_audio.get("voice_vol") is not None else 1.0, "voice_vol", allow_zero=True)
    bgm_vol = _require_finite_number(raw_audio.get("bgm_vol", 0.35) if raw_audio.get("bgm_vol") is not None else 0.35, "bgm_vol", allow_zero=True)
    video_vol = _require_finite_number(raw_audio.get("video_vol", 1.0) if raw_audio.get("video_vol") is not None else 1.0, "video_vol", allow_zero=True)
    fade_out = _require_finite_number(raw_audio.get("fade_out", 1.5) if raw_audio.get("fade_out") is not None else 1.5, "fade_out", allow_zero=True)

    out_audio: dict[str, Any] = {
        "voice": voice_path,
        "bgm": bgm_path,
        "sfx": sfx_path,
        "voice_vol": voice_vol,
        "bgm_vol": bgm_vol,
        "video_vol": video_vol,
        "fade_out": fade_out,
        "keep_video_audio": raw_keep,
    }
    raw_loudnorm = raw_audio.get("loudnorm")
    if raw_loudnorm is not None:
        if not isinstance(raw_loudnorm, bool):
            raise ValueError(f"Audio 'loudnorm' must be a boolean, got {raw_loudnorm!r}")
        if raw_loudnorm:
            out_audio["loudnorm"] = True
    raw_vp = raw_audio.get("voice_polish")
    if raw_vp is not None:
        if not isinstance(raw_vp, bool):
            raise ValueError(f"Audio 'voice_polish' must be a boolean, got {raw_vp!r}")
        if raw_vp:
            out_audio["voice_polish"] = True
    raw_sd = raw_audio.get("sfx_duck")
    if raw_sd is not None:
        if not isinstance(raw_sd, bool):
            raise ValueError(f"Audio 'sfx_duck' must be a boolean, got {raw_sd!r}")
        if raw_sd:
            out_audio["sfx_duck"] = True
    if raw_audio.get("sfx_vol") is not None:
        out_audio["sfx_vol"] = _require_finite_number(raw_audio["sfx_vol"], "sfx_vol", allow_zero=True)
    return out_audio


def validate_manifest(
    input_path: str | os.PathLike[str],
    scale: float = 1.0,
    fps_override: float | None = None,
) -> dict[str, Any]:
    """Validate a `kinearc.project.json` manifest or `.html` scene and return normalized dimensions/paths."""
    scale_val = _require_finite_number(scale, "scale", allow_zero=False)
    fps_ovr = _require_finite_number(fps_override, "fps", allow_zero=False) if fps_override is not None else None

    try:
        input_path = os.fspath(input_path)
    except TypeError:
        pass
    if not isinstance(input_path, str) or not input_path.strip() or not os.path.isfile(input_path):
        raise FileNotFoundError(f"Manifest or scene file not found: {input_path}")

    abs_p = os.path.abspath(input_path)
    project_dir = os.path.dirname(abs_p)
    ext = os.path.splitext(abs_p)[1].lower()

    if ext in {".html", ".htm"}:
        fps = fps_ovr if fps_ovr is not None else 60.0
        return {
            "kind": "scene",
            "project_dir": project_dir,
            "manifest_path": abs_p,
            "fps": fps,
            "base_width": 1920,
            "base_height": 1080,
            "width": even_dimension(1920 * scale_val),
            "height": even_dimension(1080 * scale_val),
            "scale": scale_val,
            "scenes": [{"path": abs_p, "duration": None}],
            "audio": None,
        }

    if ext != ".json":
        raise ValueError(f"Unsupported input file extension {ext!r} (expected .json or .html/.htm): {abs_p}")

    with open(abs_p, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"Project manifest must be a JSON object: {abs_p}")

    raw_fps = data.get("fps") if data.get("fps") is not None else 60.0
    fps = fps_ovr if fps_ovr is not None else _require_finite_number(raw_fps, "fps", allow_zero=False)

    raw_w = data.get("width") if data.get("width") is not None else 1920
    raw_h = data.get("height") if data.get("height") is not None else 1080
    w_num = _require_finite_number(raw_w, "width", allow_zero=False)
    h_num = _require_finite_number(raw_h, "height", allow_zero=False)
    base_width = int(round(w_num))
    base_height = int(round(h_num))
    if base_width <= 0 or base_height <= 0:
        raise ValueError(f"Project width and height must be positive integers, got {raw_w!r}x{raw_h!r}")

    raw_scenes = data.get("scenes")
    if not isinstance(raw_scenes, list) or len(raw_scenes) == 0:
        raise ValueError("Project manifest 'scenes' must be a non-empty list.")
    scenes = [_parse_scene_entry(item, project_dir) for item in raw_scenes]

    audio_norm = _parse_audio_config(data.get("audio"), project_dir)

    return {
        "kind": "project",
        "project_dir": project_dir,
        "manifest_path": abs_p,
        "fps": fps,
        "base_width": base_width,
        "base_height": base_height,
        "width": even_dimension(base_width * scale_val),
        "height": even_dimension(base_height * scale_val),
        "scale": scale_val,
        "scenes": scenes,
        "audio": audio_norm,
    }


def find_browser_executable(
    env: Mapping[str, str] | None = None,
    path_exists: Callable[[str], bool] = os.path.isfile,
    which: Callable[[str], str | None] = shutil.which,
    platform: str | None = None,
) -> str | None:
    """Locate Chrome, Edge, or Chromium executable across CHROME_PATH and standard OS paths."""
    active_env = os.environ if env is None else env
    plat = sys.platform if platform is None else platform

    chrome_env = (active_env.get("CHROME_PATH") or "").strip()
    if chrome_env:
        return chrome_env if path_exists(chrome_env) else None

    candidates: list[str] = []
    which_names: list[str] = []

    if plat.startswith("win"):
        pf = active_env.get("PROGRAMFILES") or active_env.get("ProgramFiles") or r"C:\Program Files"
        pfx86 = active_env.get("PROGRAMFILES(X86)") or active_env.get("ProgramFiles(x86)") or r"C:\Program Files (x86)"
        local_app = active_env.get("LOCALAPPDATA") or ""
        roots = [r for r in (pf, pfx86, local_app) if r]
        for root in roots:
            candidates.append(ntpath.join(root, "Google", "Chrome", "Application", "chrome.exe"))
        for root in roots:
            candidates.append(ntpath.join(root, "Microsoft", "Edge", "Application", "msedge.exe"))
        which_names = ["chrome", "google-chrome", "msedge", "chromium"]
    elif plat == "darwin":
        candidates = [
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
            "/Applications/Chromium.app/Contents/MacOS/Chromium",
        ]
        home = (active_env.get("HOME") or "").strip()
        if home:
            candidates.extend(
                [
                    posixpath.join(home, "Applications", "Google Chrome.app", "Contents", "MacOS", "Google Chrome"),
                    posixpath.join(home, "Applications", "Microsoft Edge.app", "Contents", "MacOS", "Microsoft Edge"),
                    posixpath.join(home, "Applications", "Chromium.app", "Contents", "MacOS", "Chromium"),
                ]
            )
        which_names = ["google-chrome", "chromium", "microsoft-edge"]
    else:
        which_names = [
            "google-chrome",
            "google-chrome-stable",
            "chromium",
            "chromium-browser",
            "microsoft-edge",
            "microsoft-edge-stable",
        ]
        candidates = [
            "/usr/bin/google-chrome",
            "/usr/bin/chromium",
            "/usr/bin/chromium-browser",
            "/usr/bin/microsoft-edge",
            "/snap/bin/chromium",
        ]

    if plat.startswith("linux"):
        for name in which_names:
            found = which(name)
            if found:
                return found

    for path in candidates:
        if path_exists(path):
            return path

    if not plat.startswith("linux"):
        for name in which_names:
            found = which(name)
            if found:
                return found

    return None


def _probe_node(which: Callable[[str], str | None] = shutil.which) -> dict[str, Any]:
    """Probe Node.js binary and parse major version (>= MIN_NODE_MAJOR required)."""
    node_path = which("node")
    node_version: str | None = None
    node_major: int | None = None
    if node_path:
        try:
            proc = subprocess.run(
                [node_path, "-v"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            if proc.returncode == 0:
                raw_ver = proc.stdout.strip()
                m = re.match(r"^v?(\d+)(?:\.\d+\.\d+)?", raw_ver)
                if m:
                    node_version = raw_ver
                    node_major = int(m.group(1))
        except (OSError, subprocess.SubprocessError):
            pass

    return {
        "path": node_path,
        "version": node_version,
        "major": node_major,
        "min_major": MIN_NODE_MAJOR,
        "ok": bool(node_path and node_major is not None and node_major >= MIN_NODE_MAJOR),
    }


def classify_hardware_tier(vram_gb: float | None) -> dict[str, Any]:
    """Map detected GPU VRAM (GB) into a practical kinearc model & audio tier."""
    gb = float(vram_gb) if (vram_gb is not None and math.isfinite(vram_gb) and vram_gb > 0) else 0.0
    if gb >= 22.0:
        return {
            "tier": 3,
            "label": "Workstation GPU (24GB+ VRAM)",
            "recommendations": {
                "visual_2d_vfx": "Qwen-Image-2512 / Wan 2.2 14B (local-ai-forge on Colab, or ComfyUI), Blender Cycles OPTIX",
                "assets_3d": "Pixal3D textured GLB (local-ai-forge) + auto-rig",
                "voice_tts": "Cloud neural TTS (Gemini Flash TTS / Edge TTS), or optional local VoxCPM2 voice cloning",
                "bgm_sfx": "Sonniss GDC real foley + AI music and foley through the optional local-ai-forge skill (PC or Colab) (physical-model synth optional)",
            },
        }
    if gb >= 11.0:
        return {
            "tier": 2,
            "label": "High-End GPU (12-16GB VRAM)",
            "recommendations": {
                "visual_2d_vfx": "Z-Image-Turbo and Wan 2.2 5B (local-ai-forge), IP-Adapter/ControlNet in ComfyUI, Three.js HD-2D",
                "assets_3d": "Pixal3D textured GLB (local-ai-forge), or Hunyuan3D-2mv multi-view + mesh-paint",
                "voice_tts": "Cloud neural TTS (Gemini Flash TTS / Edge TTS), or optional local VoxCPM2 voice cloning",
                "bgm_sfx": "Sonniss GDC real foley + AI music and foley through the optional local-ai-forge skill (PC or Colab) + physical-model synth",
            },
        }
    if gb >= 5.5:
        return {
            "tier": 1,
            "label": "Mid-Range GPU (6-8GB VRAM)",
            "recommendations": {
                "visual_2d_vfx": "Z-Image-Turbo and short Wan 2.2 5B clips (local-ai-forge, one at a time), Three.js HD-2D full-res",
                "assets_3d": "CC0 / procedural .glb, sprite-stacking, or Pixal3D (local-ai-forge, 8 GB)",
                "voice_tts": "Cloud neural TTS (Gemini Flash TTS / Edge TTS), or optional local Kokoro-82M / VoxCPM2 voice cloning (8 GB)",
                "bgm_sfx": "Sonniss GDC real foley + AI music and foley through the optional local-ai-forge skill (PC or Colab) + physical-model synth (UI/retro)",
            },
        }
    return {
        "tier": 0,
        "label": "CPU / Entry GPU (<=4GB VRAM)",
        "recommendations": {
            "visual_2d_vfx": "HTML/CSS+SVG motion, curated SVG/PNG cutouts, 2D pixel/sprite-stacking, or cloud image APIs",
            "assets_3d": "Lightweight CC0/procedural .glb or sprite-stacking",
            "voice_tts": "Edge TTS, Kokoro-82M (CPU), or cloud neural TTS",
            "bgm_sfx": "CC0 / Sonniss foley libraries + upgraded physical-model synth (kinearc sfx-pack)",
        },
    }


def probe_hardware(which: Callable[[str], str | None] = shutil.which) -> dict[str, Any]:
    """Detect NVIDIA GPU name & VRAM via nvidia-smi with safe CPU-only fallback."""
    gpu_name: str | None = None
    vram_gb: float | None = None
    nvsmi = which("nvidia-smi")
    if nvsmi:
        try:
            proc = subprocess.run(
                [nvsmi, "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                capture_output=True,
                text=True,
                timeout=4,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                first = proc.stdout.strip().splitlines()[0]
                parts = [p.strip() for p in first.split(",")]
                if len(parts) >= 2:
                    gpu_name = parts[0]
                    vram_gb = round(float(parts[1]) / 1024.0, 2)
        except (OSError, ValueError, subprocess.SubprocessError):
            pass

    tier_info = classify_hardware_tier(vram_gb)
    return {
        "gpu": gpu_name or "CPU-only / Unknown GPU",
        "vram_gb": vram_gb if vram_gb is not None else 0.0,
        **tier_info,
    }


def run_doctor() -> dict[str, Any]:
    """Probe Python CV deps, FFmpeg/FFprobe, Node.js 24+, Browser, and engine/render.mjs."""
    cv2_ver: str | None = None
    numpy_ver: str | None = None
    try:
        import cv2  # type: ignore[import-not-found]

        cv2_ver = getattr(cv2, "__version__", "unknown")
    except Exception:
        cv2_ver = None
    try:
        import numpy  # type: ignore[import-not-found]

        numpy_ver = getattr(numpy, "__version__", "unknown")
    except Exception:
        numpy_ver = None

    py_info = {
        "version": py_platform.python_version(),
        "executable": sys.executable,
        "cv2": cv2_ver,
        "numpy": numpy_ver,
        "ok": bool(cv2_ver and numpy_ver),
    }

    ffmpeg_path = shutil.which("ffmpeg")
    ffprobe_path = shutil.which("ffprobe")
    ffmpeg_info = {"path": ffmpeg_path, "ok": bool(ffmpeg_path)}
    ffprobe_info = {"path": ffprobe_path, "ok": bool(ffprobe_path)}

    node_info = _probe_node()
    browser_path = find_browser_executable()
    browser_info = {"path": browser_path, "ok": bool(browser_path)}

    engine_ready = bool(os.path.isfile(ENGINE_RENDER))
    all_ok = bool(
        py_info["ok"]
        and ffmpeg_info["ok"]
        and ffprobe_info["ok"]
        and node_info["ok"]
        and browser_info["ok"]
        and engine_ready
    )

    hardware_info = probe_hardware()
    return {
        "python": py_info,
        "ffmpeg": ffmpeg_info,
        "ffprobe": ffprobe_info,
        "node": node_info,
        "browser": browser_info,
        "engine_ready": engine_ready,
        "hardware": hardware_info,
        "artcraft": find_artcraft(),
        "ok": all_ok,
    }


def _require_engine_and_node() -> str:
    """Verify engine/render.mjs and Node.js executable exist before spawning Node."""
    if not os.path.isfile(ENGINE_RENDER):
        raise FileNotFoundError(
            f"kinearc native render engine not found: {ENGINE_RENDER} (expected engine/render.mjs)."
        )
    node_path = shutil.which("node")
    if not node_path:
        raise FileNotFoundError("Node.js executable ('node') not found on PATH.")
    return node_path


def _engine_env() -> dict[str, str]:
    """Build subprocess environment with CHROME_PATH populated when discoverable."""
    env = os.environ.copy()
    if not (env.get("CHROME_PATH") or "").strip():
        browser = find_browser_executable(env=env)
        if browser:
            env["CHROME_PATH"] = browser
    return env


def _ensure_utf8_stream(stream: Any) -> None:
    """Reconfigure a text stream to UTF-8 with replacement error handling when supported."""
    reconfigure = getattr(stream, "reconfigure", None)
    if callable(reconfigure):
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def _write_stdout_utf8(line: str) -> None:
    """Write a line to stdout safely without raising UnicodeEncodeError on non-UTF-8 pipes."""
    try:
        sys.stdout.write(line)
    except UnicodeEncodeError:
        buf = getattr(sys.stdout, "buffer", None)
        if buf is not None:
            buf.write(line.encode("utf-8", errors="replace"))
            buf.flush()
            return
        enc = getattr(sys.stdout, "encoding", None) or "ascii"
        sys.stdout.write(line.encode(enc, errors="replace").decode(enc, errors="replace"))
    sys.stdout.flush()


def _run_streaming_node(cmd: list[str], env: dict[str, str], *, stream_stdout: bool) -> int:
    """Execute a Node engine command, forwarding stdout line-by-line when requested."""
    if not stream_stdout:
        proc = subprocess.run(cmd, env=env, check=False)
        if proc.returncode != 0:
            raise subprocess.CalledProcessError(proc.returncode, cmd)
        return 0

    _ensure_utf8_stream(sys.stdout)
    proc = subprocess.Popen(
        cmd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )
    waited_rc: int | None = None
    try:
        if proc.stdout is not None:
            for line in proc.stdout:
                _write_stdout_utf8(line)
    except BaseException:
        if proc.poll() is None:
            proc.kill()
        raise
    finally:
        if proc.stdout is not None:
            try:
                proc.stdout.close()
            except OSError:
                pass
        try:
            waited_rc = proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            waited_rc = proc.wait()

    rc = proc.returncode if getattr(proc, "returncode", None) is not None else waited_rc
    return 1 if rc is None else rc


def find_artcraft() -> dict[str, str]:
    """Return the ArtCraft command-line programs on this computer, by app name."""
    roots = [os.environ.get("KINEARC_ARTCRAFT"), os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "ArtCraft")]
    if os.name == "nt":
        roots += [f"{drive}:\\ArtCraft" for drive in "CDEFGH"]
    found: dict[str, str] = {}
    for app in ARTCRAFT_APPS:
        program = f"{app.lower()}-cli"
        hits = [str(p) for root in roots if root and os.path.isdir(root) for p in sorted(Path(root).glob(f"{app}*/**/{program}*")) if p.stem == program]
        path = hits[0] if hits else shutil.which(program)
        if path:
            found[app] = path
    return found


def cmd_doctor(args: argparse.Namespace) -> int:
    """Run environment diagnostics and print JSON or human-readable summary."""
    report = run_doctor()
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        py = report["python"]
        node = report["node"]
        print(f"kinearc Environment Doctor (ok={report['ok']})")
        print(f"  Python : {py['version']} (cv2={py['cv2']}, numpy={py['numpy']}) -> {'OK' if py['ok'] else 'MISSING'}")
        print(f"  FFmpeg : {report['ffmpeg']['path'] or 'not found'} -> {'OK' if report['ffmpeg']['ok'] else 'MISSING'}")
        print(f"  FFprobe: {report['ffprobe']['path'] or 'not found'} -> {'OK' if report['ffprobe']['ok'] else 'MISSING'}")
        print(f"  Node.js: {node['version'] or 'not found'} (min v{node['min_major']}) -> {'OK' if node['ok'] else 'MISSING/OLD'}")
        print(f"  Browser: {report['browser']['path'] or 'not found'} -> {'OK' if report['browser']['ok'] else 'MISSING'}")
        print(f"  Engine : {ENGINE_RENDER} -> {'READY' if report['engine_ready'] else 'NOT BUILT'}")
        hw = report.get("hardware")
        if isinstance(hw, dict):
            print(f"  HW Tier: Tier {hw['tier']} ({hw['label']}) | GPU: {hw['gpu']} ({hw['vram_gb']} GB)")
        found = ", ".join(report["artcraft"]) or "not installed"
        print(f"  ArtCraft (optional, edit every layer by hand): {found} -> references/artcraft.md")
    if args.strict and not report["ok"]:
        return 1
    return 0


def cmd_stills(args: argparse.Namespace) -> int:
    """Validate scene/scale/times and invoke `node engine/render.mjs stills`."""
    abs_scene = _resolve_existing_file(args.scene, os.getcwd(), "Scene")
    scale_val = _require_finite_number(args.scale, "scale", allow_zero=False)
    raw_times = [t.strip() for t in str(args.times).split(",") if t.strip()]
    if not raw_times:
        raise ValueError("--times must provide at least one timestamp in seconds (e.g. '0,1.5,3.0').")
    for tok in raw_times:
        _require_finite_number(tok, "timestamp", allow_zero=True)

    node_path = _require_engine_and_node()
    cmd = [
        node_path,
        ENGINE_RENDER,
        "stills",
        "--scene",
        abs_scene,
        "--out_dir",
        os.path.abspath(args.out_dir),
        "--times",
        ",".join(raw_times),
        "--scale",
        str(scale_val),
    ]
    for flag in ("width", "height"):
        val = getattr(args, flag, None)
        if val is not None:
            cmd += [f"--{flag}", str(int(_require_finite_number(val, flag, allow_zero=False)))]
    return _run_streaming_node(cmd, _engine_env(), stream_stdout=False)


def _require_approval(project: str, args: argparse.Namespace) -> None:
    """Stop a full-size render until the owner approved the steps before the film."""
    if args.draft or args.no_workflow:
        return
    if SCRIPTS_DIR not in sys.path:
        sys.path.insert(0, SCRIPTS_DIR)
    from next_step import render_block

    reason = render_block(project)
    if reason:
        raise ValueError(reason)


def cmd_layers(args: argparse.Namespace) -> int:
    """Render every piece of a project as its own file for an editing program."""
    manifest = validate_manifest(args.project, scale=min(args.scale, 0.5) if args.draft else args.scale)
    _require_approval(manifest["manifest_path"], args)
    cmd = [
        _require_engine_and_node(),
        ENGINE_RENDER,
        "layers",
        "--project",
        manifest["manifest_path"],
        "--out_dir",
        os.path.abspath(args.out_dir),
        "--scale",
        str(manifest["scale"]),
    ]
    return _run_streaming_node(cmd, _engine_env(), stream_stdout=False)


def cmd_render(args: argparse.Namespace) -> int:
    """Validate manifest/assets first, verify engine/render.mjs, then invoke `node engine/render.mjs render`."""
    manifest = validate_manifest(args.project, scale=min(args.scale, 0.5) if args.draft else args.scale, fps_override=args.fps)
    _require_approval(manifest["manifest_path"], args)
    if isinstance(args.crf, bool) or args.crf < 0 or args.crf > 51:
        raise ValueError(f"crf must be an integer in [0, 51], got {args.crf!r}")

    node_path = _require_engine_and_node()
    cmd = [
        node_path,
        ENGINE_RENDER,
        "render",
        "--project",
        manifest["manifest_path"],
        "--out",
        os.path.abspath(args.out),
        "--scale",
        str(manifest["scale"]),
        "--fps",
        str(manifest["fps"]),
        "--crf",
        str(args.crf),
    ]
    if args.json_progress:
        cmd.append("--json-progress")
    code = _run_streaming_node(cmd, _engine_env(), stream_stdout=bool(args.json_progress))
    if code == 0 and not args.draft and not args.no_workflow:
        from next_step import note_render

        note_render(manifest["manifest_path"], os.path.abspath(args.out))
    return code


def _delegate_to_module(subcommand: str, rest_args: list[str]) -> int:
    """Import and invoke a toolkit script's `main()` with remaining CLI arguments."""
    filename, module_name, _ = PASSTHROUGH_SCRIPTS[subcommand]
    if SCRIPTS_DIR not in sys.path:
        sys.path.insert(0, SCRIPTS_DIR)
    mod = importlib.import_module(module_name)
    main_fn = getattr(mod, "main")
    sig = inspect.signature(main_fn)
    positional_params = [
        p
        for p in sig.parameters.values()
        if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.VAR_POSITIONAL)
    ]
    if positional_params:
        result = main_fn(rest_args)
    else:
        script_path = os.path.join(SCRIPTS_DIR, filename)
        old_argv = sys.argv
        sys.argv = [script_path, *rest_args]
        try:
            result = main_fn()
        finally:
            sys.argv = old_argv
    return int(result) if isinstance(result, int) and not isinstance(result, bool) else 0


def _grouped_help(summaries: Mapping[str, str]) -> str:
    lines: list[str] = []
    for title, names in COMMAND_GROUPS.items():
        lines.append(f"{title}:")
        for name in names:
            lines += textwrap.wrap(
                summaries[name], width=96, initial_indent=f"  {name:<14} ", subsequent_indent=" " * 17
            )
        lines.append("")
    return "\n".join([*lines, "Options of one command: kinearc_cli.py <command> --help"])


def build_parser() -> argparse.ArgumentParser:
    """Create the unified kinearc CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="kinearc_cli.py",
        usage="kinearc_cli.py <command> [options]",
        description="Make, edit and check videos from code. A whole video starts with `next`.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(
        dest="command", required=True, prog="kinearc_cli.py", metavar="<command>", help=argparse.SUPPRESS
    )
    builtin_help = {
        "doctor": "Check Python CV libs, FFmpeg/FFprobe, Node.js 24+, Browser, and engine readiness.",
        "render": "Validate project/scene manifest and render MP4 via engine/render.mjs.",
        "layers": "Render each piece as its own transparent clip for ArtCraft or another editor.",
        "stills": "Capture deterministic still PNGs at specified timestamps via engine/render.mjs.",
    }
    parser.epilog = _grouped_help({**builtin_help, **{name: spec[2] for name, spec in PASSTHROUGH_SCRIPTS.items()}})

    p_doc = sub.add_parser("doctor", help=builtin_help["doctor"])
    p_doc.add_argument("--json", action="store_true", help="Output machine-readable JSON diagnostics")
    p_doc.add_argument("--strict", action="store_true", help="Exit with code 1 if any core dependency is missing")
    p_doc.set_defaults(func=cmd_doctor)

    p_ren = sub.add_parser("render", help=builtin_help["render"])
    p_ren.add_argument("--project", required=True, help="Path to kinearc.project.json or standalone .html scene")
    p_ren.add_argument("--out", required=True, help="Output MP4 file path")
    p_ren.add_argument("--scale", type=float, default=1.0, help="Resolution scale factor (e.g. 2 for 4K)")
    p_ren.add_argument("--fps", type=float, default=None, help="Override FPS (defaults to manifest FPS or 60)")
    p_ren.add_argument("--crf", type=int, default=16, help="H.264 CRF quality (default: 16)")
    p_ren.add_argument("--json-progress", action="store_true", help="Stream newline-delimited JSON progress events")
    p_ren.add_argument("--draft", action="store_true", help="Half-size draft, allowed before the owner approved the earlier steps")
    p_ren.add_argument("--no-workflow", metavar="REASON", help="Full render of a clip that is not a finished piece, such as a test or an example")
    p_ren.set_defaults(func=cmd_render)

    p_stills = sub.add_parser("stills", help=builtin_help["stills"])
    p_stills.add_argument("--scene", required=True, help="Path to standalone deterministic .html scene")
    p_stills.add_argument("--out_dir", default=".kinearc_analysis/stills", help="Directory to save still PNGs")
    p_stills.add_argument("--times", required=True, help="Comma-separated timestamps in seconds (e.g. 0,1.25,2.5)")
    p_stills.add_argument("--scale", type=float, default=1.0, help="Resolution scale factor (default: 1)")
    p_stills.add_argument("--width", type=int, default=None, help="Logical width for a standalone .html scene (default 1920; 1080 for 9:16)")
    p_stills.add_argument("--height", type=int, default=None, help="Logical height for a standalone .html scene (default 1080; 1920 for 9:16)")
    p_stills.set_defaults(func=cmd_stills)

    p_layers = sub.add_parser("layers", help=builtin_help["layers"])
    p_layers.add_argument("--project", required=True, help="Path to kinearc.project.json")
    p_layers.add_argument("--out_dir", required=True, help="Folder for the separate clips and pictures")
    p_layers.add_argument("--scale", type=float, default=1.0, help="Resolution scale factor (e.g. 2 for 4K)")
    p_layers.add_argument("--draft", action="store_true", help="Half-size pieces, allowed before the owner approved the earlier steps")
    p_layers.add_argument("--no-workflow", metavar="REASON", help="Pieces of a clip that is not a finished piece, such as a test or an example")
    p_layers.set_defaults(func=cmd_layers)

    for cmd_name, (_, _, help_text) in PASSTHROUGH_SCRIPTS.items():
        p_pass = sub.add_parser(cmd_name, add_help=False, help=help_text)
        p_pass.add_argument("rest", nargs=argparse.REMAINDER)

    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint supporting `doctor`, `render`, `stills`, and toolkit passthrough subcommands."""
    _ensure_utf8_stream(sys.stderr)
    argv_list = list(sys.argv[1:] if argv is None else argv)
    if argv_list and argv_list[0] in PASSTHROUGH_SCRIPTS:
        return _delegate_to_module(argv_list[0], argv_list[1:])

    parser = build_parser()
    args = parser.parse_args(argv_list)
    return int(args.func(args))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        print(f"[kinearc] Error: {exc}", file=sys.stderr)
        sys.exit(1)
    except subprocess.CalledProcessError as exc:
        sys.exit(exc.returncode or 1)
