#!/usr/bin/env python3
"""
ai_bridge.py — Shared Local AI Orchestrator, GPU Slot Lock & 3D/SFX Backend Bridge for kinearc.

Uses a configurable isolated CUDA virtual environment (`KINEARC_AI_DIR` or `~/.kinearc/ai`)
and shares `gpu_slot.lock` so heavy 6-8 GB VRAM models never collide on an 8 GB GPU.
Zero external dependencies in core Python; heavy AI libraries live strictly inside `<AI_BASE_DIR>/.venv_ai`
(and optional `<AI_BASE_DIR>/.venv_tts` for local voice cloning).
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Iterator

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import local_ai_forge  # noqa: E402

REPO_SPECS: dict[str, dict[str, Any]] = {
    "triposr": {
        "dir": "TripoSR",
        "vram_gb": 6,
        "purpose": "Fast Image-to-3D mesh -> .glb (~6 GB VRAM, 1-2s per mesh)",
    },
}


def _read_dotenv_value(env_file: Path, keys: tuple[str, ...]) -> str | None:
    """Safely read specific non-secret directory keys from a local .env file."""
    if not env_file.is_file():
        return None
    try:
        for raw in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip()
            if k in keys:
                val = v.strip().strip('"').strip("'")
                if val:
                    return val
    except OSError:
        return None
    return None


def get_ai_base_dir() -> Path:
    """
    Resolve local AI base directory cleanly outside the repo (and off C: / cloud drives when configured).
    Resolution order:
      1. `KINEARC_AI_DIR` environment variable
      2. `~/.kinearc/.env` (`KINEARC_AI_DIR=...`)
      3. Fallback: `~/.kinearc/ai`
    """
    raw = os.environ.get("KINEARC_AI_DIR", "").strip()
    if raw:
        return Path(raw).expanduser().resolve()

    home = Path.home()
    found = _read_dotenv_value(home / ".kinearc" / ".env", ("KINEARC_AI_DIR",))
    if found:
        return Path(found).expanduser().resolve()

    return (home / ".kinearc" / "ai").resolve()


def get_ai_paths(base_dir: Path | None = None) -> dict[str, Path]:
    base = (base_dir or get_ai_base_dir()).resolve()
    return {
        "base": base,
        "repos": base / "repos",
        "venv": base / ".venv_ai",
        "venv_tts": base / ".venv_tts",
        "cache": base / "cache",
        "hf_home": base / "cache" / "huggingface",
        "torch_home": base / "cache" / "torch",
        "uv_cache": base / "cache" / "uv",
        "pip_cache": base / "cache" / "pip",
        "lock": base / "gpu_slot.lock",
    }


def ai_subprocess_env(base_dir: Path | None = None) -> dict[str, str]:
    p = get_ai_paths(base_dir)
    env = os.environ.copy()
    env["HF_HOME"] = str(p["hf_home"])
    env["TORCH_HOME"] = str(p["torch_home"])
    env["XDG_CACHE_HOME"] = str(p["cache"])
    env["UV_CACHE_DIR"] = str(p["uv_cache"])
    env["PIP_CACHE_DIR"] = str(p["pip_cache"])
    env["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def find_ai_python(base_dir: Path | None = None) -> Path | None:
    venv = get_ai_paths(base_dir)["venv"]
    for cand in (venv / "Scripts" / "python.exe", venv / "bin" / "python"):
        if cand.is_file():
            return cand
    return None


def find_tts_python(base_dir: Path | None = None) -> Path | None:
    """Locate optional isolated `.venv_tts` Python (keeps Chatterbox deps separate from `.venv_ai`)."""
    venv = get_ai_paths(base_dir)["venv_tts"]
    for cand in (venv / "Scripts" / "python.exe", venv / "bin" / "python"):
        if cand.is_file():
            return cand
    return None


def detect_gpu() -> dict[str, Any]:
    smi = shutil.which("nvidia-smi")
    if not smi:
        return {"has_nvidia_gpu": False, "gpu_name": None, "vram_mb": 0, "free_vram_mb": 0}
    try:
        out = subprocess.check_output(
            [smi, "--query-gpu=name,memory.total,memory.free", "--format=csv,noheader"],
            text=True,
            timeout=5,
        ).strip()
        first = out.splitlines()[0] if out else ""
        parts = [p.strip() for p in first.split(",")]
        name = parts[0] if parts else None
        vram_mb = int("".join(ch for ch in (parts[1] if len(parts) > 1 else "0") if ch.isdigit()) or "0")
        free_mb = int("".join(ch for ch in (parts[2] if len(parts) > 2 else "0") if ch.isdigit()) or "0")
        return {"has_nvidia_gpu": True, "gpu_name": name, "vram_mb": vram_mb, "free_vram_mb": free_mb}
    except Exception:
        return {"has_nvidia_gpu": False, "gpu_name": None, "vram_mb": 0, "free_vram_mb": 0}


class InsufficientVramError(RuntimeError):
    """Raised when free GPU VRAM is below a safe threshold for a local AI job."""


@contextlib.contextmanager
def gpu_slot_lock(timeout_sec: float = 300.0, base_dir: Path | None = None) -> Iterator[Path]:
    """Cross-process exclusive GPU lock shared across kinearc and any co-located local AI runner."""
    lock_path = get_ai_paths(base_dir)["lock"]
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    fh = open(lock_path, "a+")
    start = time.monotonic()
    try:
        while True:
            try:
                if os.name == "nt":
                    import msvcrt

                    fh.seek(0)
                    msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.monotonic() - start > timeout_sec:
                    raise TimeoutError(f"Timed out waiting for active GPU job ({lock_path})")
                time.sleep(0.5)
        yield lock_path
    finally:
        try:
            if os.name == "nt":
                import msvcrt

                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass
        fh.close()


def _kill_proc_tree(proc: subprocess.Popen[str]) -> None:
    if proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
    else:
        proc.kill()
    try:
        proc.wait(timeout=5)
    except Exception:
        pass


def run_isolated_gpu_job(
    cmd: list[str],
    *,
    min_free_vram_mb: int = 3800,
    cwd: Path | None = None,
    timeout_sec: float = 300.0,
    base_dir: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    """Serialize via gpu_slot_lock, verify free VRAM, run ephemeral child process, and reap cleanly."""
    with gpu_slot_lock(timeout_sec=timeout_sec, base_dir=base_dir):
        gpu = detect_gpu()
        if min_free_vram_mb > 0 and gpu["has_nvidia_gpu"] and gpu["free_vram_mb"] < min_free_vram_mb:
            raise InsufficientVramError(
                f"Free VRAM too low ({gpu['free_vram_mb']} MB free vs {min_free_vram_mb} MB required). "
                "Close heavy GPU applications or choose a lighter tier."
            )
        proc = subprocess.Popen(
            cmd,
            cwd=str(cwd) if cwd else None,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=ai_subprocess_env(base_dir),
        )
        try:
            stdout, stderr = proc.communicate(timeout=timeout_sec)
            return subprocess.CompletedProcess(cmd, proc.returncode, stdout, stderr)
        except BaseException:
            _kill_proc_tree(proc)
            raise


def probe_venv_modules(
    modules: list[str],
    base_dir: Path | None = None,
    python_exe: Path | None = None,
) -> dict[str, bool]:
    ai_py = python_exe or find_ai_python(base_dir)
    if not ai_py:
        return {m: False for m in modules}
    code = (
        "import importlib.util as u, json, sys; "
        "mods = json.loads(sys.argv[1]); "
        "print(json.dumps({m: bool(u.find_spec(m)) for m in mods}))"
    )
    try:
        res = subprocess.run(
            [str(ai_py), "-c", code, json.dumps(modules)],
            capture_output=True,
            text=True,
            timeout=25,
            env=ai_subprocess_env(base_dir),
        )
        if res.returncode == 0 and res.stdout.strip():
            return json.loads(res.stdout.strip())
    except Exception:
        pass
    return {m: False for m in modules}


def find_blender_runner(base_dir: Path | None = None) -> dict[str, Any] | None:
    """Locate desktop `blender` binary or headless `bpy` inside `.venv_ai` / current Python."""
    exe = shutil.which("blender")
    if not exe and os.name == "nt":
        bf = Path("C:/Program Files/Blender Foundation")
        if bf.is_dir():
            cands = sorted(bf.glob("*/blender.exe"), reverse=True)
            if cands:
                exe = str(cands[0])
    if exe:
        return {"kind": "blender_cli", "executable": exe}

    ai_py = find_ai_python(base_dir)
    candidates = ([ai_py] if ai_py else []) + [Path(sys.executable)]
    for cand in candidates:
        try:
            res = subprocess.run(
                [str(cand), "-c", "import bpy; print(bpy.app.version_string)"],
                capture_output=True,
                text=True,
                timeout=20,
                env=ai_subprocess_env(base_dir),
            )
            if res.returncode == 0 and res.stdout.strip():
                return {"kind": "headless_bpy", "executable": str(cand), "bpy_version": res.stdout.strip()}
        except Exception:
            continue
    return None


def check_ai_status(base_dir: Path | None = None) -> dict[str, Any]:
    paths = get_ai_paths(base_dir)
    ai_py = find_ai_python(base_dir)
    gpu = detect_gpu()
    venv_mods = probe_venv_modules(
        [
            "torch",
            "bpy",
            "diffusers",
            "transformers",
            "trimesh",
            "edge_tts",
            "faster_whisper",
            "kokoro_onnx",
            "chatterbox",
        ],
        base_dir=base_dir,
    )
    blender = find_blender_runner(base_dir)

    backends: dict[str, dict[str, Any]] = {}
    for key, spec in REPO_SPECS.items():
        repo_path = paths["repos"] / spec["dir"]
        backends[key] = {
            "ready": bool(ai_py and repo_path.is_dir()),
            "repo_path": str(repo_path),
            "vram_gb_required": spec["vram_gb"],
            "purpose": spec["purpose"],
        }

    tts_py = find_tts_python(base_dir)
    tts_mods = probe_venv_modules(["kokoro_onnx", "chatterbox"], base_dir=base_dir, python_exe=tts_py) if tts_py else {}

    voice_backends = {
        "edge_tts": bool(venv_mods.get("edge_tts")),
        "faster_whisper": bool(venv_mods.get("faster_whisper")),
        "kokoro_onnx": bool(venv_mods.get("kokoro_onnx") or tts_mods.get("kokoro_onnx")),
        "chatterbox": bool(venv_mods.get("chatterbox") or tts_mods.get("chatterbox")),
    }

    return {
        "ai_base_dir": str(paths["base"]),
        "venv_ready": ai_py is not None,
        "ai_python": str(ai_py) if ai_py else None,
        "tts_python": str(tts_py) if tts_py else None,
        "lock_file": str(paths["lock"]),
        "gpu": gpu,
        "blender": blender,
        "modules": venv_mods,
        "backends": backends,
        "audio_blockers": {kind: local_ai_forge.blockers(kind) for kind in ("sfx", "music")},
        "voice_backends": voice_backends,
    }


def generate_sfx(prompt: str, out_path: str | Path, *, duration: float = 3.0, seed: int = 42, where: str = "pc") -> dict[str, Any]:
    """Generate one SFX WAV with the local-ai-forge skill, on this PC or on Colab."""
    out = Path(out_path).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="kinearc_sfx_") as tmp:
        res = local_ai_forge.run([{"name": "take", "kind": "sfx", "prompt": prompt, "duration": duration, "seed": seed}], tmp, where, get_ai_paths()["lock"])
        shutil.move(Path(tmp) / "take_1.wav", out)
    return {"ok": True, "out": str(out), "duration": duration, "seed": seed, "model": res["models"][0], "licence": res["licence"]}


def image_to_glb(
    image_path: str | Path,
    out_glb: str | Path,
    *,
    backend: str = "auto",
) -> dict[str, Any]:
    """Convert a 2D concept image into a `.glb` 3D mesh with an optional local TripoSR install."""
    img = Path(image_path).resolve()
    if not img.is_file():
        raise FileNotFoundError(f"Input image not found: {img}")
    out = Path(out_glb).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)

    paths = get_ai_paths()
    ai_py = find_ai_python()
    triposr_dir = paths["repos"] / "TripoSR"

    use_local = backend in ("auto", "triposr") and ai_py is not None and triposr_dir.is_dir()
    if use_local:
        with tempfile.TemporaryDirectory(prefix="kinearc_triposr_") as tmp:
            res = run_isolated_gpu_job(
                [str(ai_py), str(triposr_dir / "run.py"), str(img), "--output-dir", tmp, "--model-save-format", "glb"],
                min_free_vram_mb=4200,
                cwd=triposr_dir,
                timeout_sec=240.0,
            )
            glbs = list(Path(tmp).rglob("*.glb"))
            if res.returncode == 0 and glbs:
                shutil.copy2(glbs[0], out)
                return {"ok": True, "backend": "triposr", "out": str(out)}
            if backend == "triposr":
                raise RuntimeError(f"TripoSR failed (rc={res.returncode}): {res.stderr[-400:]}")

    raise RuntimeError(
        "Image-to-3D needs the optional TripoSR install "
        f"(expected at {triposr_dir}, with `.venv_ai`). "
        "Without it, use `asset3d procedural`, a CC0 .glb, or a .glb made in another tool; every scene accepts any .glb."
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ai_bridge.py",
        description="kinearc shared local AI status, GPU lock, Image-to-GLB, and Tier-2 SFX bridge.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_st = sub.add_parser("status", help="Inspect shared local AI venv, GPU VRAM, bpy OPTIX, and backends.")
    p_st.add_argument("--json", action="store_true", help="Print JSON diagnostics")

    p_sfx = sub.add_parser("sfx-ai", help="Generate one SFX WAV through the local-ai-forge skill.")
    p_sfx.add_argument("--prompt", required=True, help="Text description of sound effect")
    p_sfx.add_argument("--out", required=True, help="Output WAV path")
    p_sfx.add_argument("--duration", type=float, default=3.0, help="Duration in seconds")
    p_sfx.add_argument("--seed", type=int, default=42, help="Deterministic RNG seed")
    p_sfx.add_argument("--where", choices=("pc", "colab"), default="pc")

    p_3d = sub.add_parser("image-to-3d", help="Convert a 2D image into a .glb mesh via local TripoSR.")
    p_3d.add_argument("--image", required=True, help="Input PNG/JPG concept image")
    p_3d.add_argument("--out", required=True, help="Output .glb path")
    p_3d.add_argument("--backend", choices=("auto", "triposr"), default="auto")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "status":
        report = check_ai_status()
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            gpu = report["gpu"]
            bl = report["blender"]
            print(f"kinearc Shared AI Bridge (base={report['ai_base_dir']})")
            print(f"  GPU    : {gpu['gpu_name'] or 'none'} ({gpu['free_vram_mb']}/{gpu['vram_mb']} MB free)")
            print(f"  Venv   : {report['ai_python'] or 'missing'}")
            print(f"  Blender: {bl['kind'] + ' ' + bl.get('bpy_version', '') if bl else 'not found'}")
            print(f"  Voice  : {json.dumps(report['voice_backends'])}")
            ready_3d = [k for k, v in report["backends"].items() if v.get("ready")]
            print(f"  Tier 2 : {', '.join(ready_3d) if ready_3d else 'none'}")
            for kind, why in report["audio_blockers"].items():
                print(f"  AI {kind:<5}: {'; '.join(why) or 'ready on this PC'}")
        return 0
    if args.command == "sfx-ai":
        res = generate_sfx(args.prompt, args.out, duration=args.duration, seed=args.seed, where=args.where)
        print(json.dumps(res, indent=2))
        return 0
    if args.command == "image-to-3d":
        res = image_to_glb(args.image, args.out, backend=args.backend)
        print(json.dumps(res, indent=2))
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
