#!/usr/bin/env python3
"""
ai_bridge.py — Shared Local AI Orchestrator, GPU Slot Lock & 3D/SFX Backend Bridge for kinearc.

Reuses an existing off-C: isolated CUDA virtual environment (KINEARC_AI_DIR or ROBLOX_FORGE_AI_DIR)
and shares `gpu_slot.lock` so heavy 6-8 GB VRAM models never collide on an 8 GB GPU.
Zero external dependencies in core Python; heavy AI libraries live strictly inside `<AI_BASE_DIR>/.venv_ai`.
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

REPO_SPECS: dict[str, dict[str, Any]] = {
    "triposr": {
        "dir": "TripoSR",
        "vram_gb": 6,
        "purpose": "Fast Image-to-3D mesh -> .glb (~6 GB VRAM, 1-2s per mesh)",
    },
    "hunyuan3d": {
        "dir": "Hunyuan3D-2",
        "vram_gb": 8,
        "purpose": "High-detail Image-to-3D + PBR textures -> .glb (~6-8 GB low-VRAM)",
    },
    "unirig": {
        "dir": "UniRig",
        "vram_gb": 8,
        "purpose": "Universal AI Auto-Rigging + skin weights (8 GB VRAM)",
    },
    "momask": {
        "dir": "momask-codes",
        "vram_gb": 6,
        "purpose": "Text-to-3D Human Motion BVH -> .glb (<8 GB VRAM)",
    },
    "stable_audio": {
        "dir": "stable-audio-open",
        "hf_model": "stabilityai/stable-audio-open-1.0",
        "vram_gb": 6,
        "purpose": "Local AI Text-to-SFX (Stable Audio Open 1.0 via diffusers, 44.1 kHz stereo)",
    },
}

STABLE_AUDIO_MODEL = REPO_SPECS["stable_audio"]["hf_model"]
STABLE_AUDIO_NEGATIVE = "low quality, muffled, noisy, distorted, room reverb, speech, music"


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
    Resolve shared local AI base directory cleanly off C: / OneDrive when configured.
    Resolution order:
      1. `KINEARC_AI_DIR` env var
      2. `ROBLOX_FORGE_AI_DIR` env var
      3. `~/.kinearc/.env` (`KINEARC_AI_DIR` / `ROBLOX_FORGE_AI_DIR`)
      4. `~/.roblox_forge/.env` (`ROBLOX_FORGE_AI_DIR`)
      5. Auto-detect existing shared off-C: venv (`E:/RobloxForge_AI` or `D:/RobloxForge_AI`)
      6. Fallback: `~/.kinearc/ai`
    """
    for env_key in ("KINEARC_AI_DIR", "ROBLOX_FORGE_AI_DIR"):
        raw = os.environ.get(env_key, "").strip()
        if raw:
            return Path(raw).expanduser().resolve()

    home = Path.home()
    for env_file in (home / ".kinearc" / ".env", home / ".roblox_forge" / ".env"):
        found = _read_dotenv_value(env_file, ("KINEARC_AI_DIR", "ROBLOX_FORGE_AI_DIR"))
        if found:
            return Path(found).expanduser().resolve()

    if os.name == "nt":
        for drive in ("E:/", "D:/"):
            cand = Path(drive) / "RobloxForge_AI"
            if (cand / ".venv_ai").is_dir():
                return cand.resolve()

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
    """Locate optional isolated `.venv_tts` Python (keeps Chatterbox/F5-TTS deps separate from `.venv_ai`)."""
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
            "f5_tts",
            "chatterbox",
        ],
        base_dir=base_dir,
    )
    blender = find_blender_runner(base_dir)

    backends: dict[str, dict[str, Any]] = {}
    for key, spec in REPO_SPECS.items():
        repo_path = paths["repos"] / spec["dir"]
        if key == "stable_audio":
            hf_slug = "models--" + spec["hf_model"].replace("/", "--")
            cached = (paths["hf_home"] / "hub" / hf_slug).is_dir()
            ready = bool(ai_py and venv_mods.get("diffusers") and venv_mods.get("transformers") and cached)
            backends[key] = {
                "ready": ready,
                "weights_cached": cached,
                "vram_gb_required": spec["vram_gb"],
                "purpose": spec["purpose"],
            }
        else:
            cloned = repo_path.is_dir()
            backends[key] = {
                "ready": bool(ai_py and cloned),
                "repo_path": str(repo_path),
                "vram_gb_required": spec["vram_gb"],
                "purpose": spec["purpose"],
            }

    tts_py = find_tts_python(base_dir)
    tts_mods = probe_venv_modules(["kokoro_onnx", "f5_tts", "chatterbox"], base_dir=base_dir, python_exe=tts_py) if tts_py else {}

    voice_backends = {
        "edge_tts": bool(venv_mods.get("edge_tts")),
        "faster_whisper": bool(venv_mods.get("faster_whisper")),
        "kokoro_onnx": bool(venv_mods.get("kokoro_onnx") or tts_mods.get("kokoro_onnx")),
        "f5_tts": bool(venv_mods.get("f5_tts") or tts_mods.get("f5_tts")),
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
        "voice_backends": voice_backends,
    }


def generate_sfx_tier2(
    prompt: str,
    out_path: str | Path,
    *,
    duration: float = 3.0,
    seed: int = 42,
    negative_prompt: str = STABLE_AUDIO_NEGATIVE,
    steps: int = 40,
) -> dict[str, Any]:
    """Generate a 44.1 kHz stereo SFX WAV using cached Stable Audio Open 1.0 inside `.venv_ai`."""
    ai_py = find_ai_python()
    if not ai_py:
        raise RuntimeError("Local AI venv not found. Set KINEARC_AI_DIR or install .venv_ai.")

    out = Path(out_path).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    dur_clamped = max(0.5, min(45.0, float(duration)))

    worker = f"""
import sys, torch, soundfile as sf
from diffusers import StableAudioPipeline

out_wav = sys.argv[1]
prompt = sys.argv[2]
neg = sys.argv[3]
dur = float(sys.argv[4])
seed = int(sys.argv[5])
steps = int(sys.argv[6])

device = "cuda" if torch.cuda.is_available() else "cpu"
dtype = torch.float16 if device == "cuda" else torch.float32
pipe = StableAudioPipeline.from_pretrained({STABLE_AUDIO_MODEL!r}, torch_dtype=dtype, local_files_only=True)
pipe = pipe.to(device)
gen = torch.Generator(device=device).manual_seed(seed)
audio = pipe(
    prompt,
    negative_prompt=neg,
    num_inference_steps=steps,
    audio_end_in_s=dur,
    num_waveforms_per_prompt=1,
    generator=gen,
).audios
wav = audio[0].T.float().cpu().numpy()
peak = float(abs(wav).max()) if wav.size else 1.0
if peak > 1e-6:
    wav = wav * (0.89 / peak)
sf.write(out_wav, wav, pipe.vae.sampling_rate)
print("SAVED:" + out_wav)
"""
    with tempfile.NamedTemporaryFile("w", suffix="_kinearc_sfx.py", delete=False, encoding="utf-8") as tf:
        tf.write(worker)
        script_path = Path(tf.name)
    try:
        res = run_isolated_gpu_job(
            [str(ai_py), str(script_path), str(out), prompt, negative_prompt, str(dur_clamped), str(seed), str(steps)],
            min_free_vram_mb=4200,
            timeout_sec=240.0,
        )
        if res.returncode != 0 or not out.is_file():
            raise RuntimeError(f"Stable Audio Open failed (rc={res.returncode}): {res.stderr[-400:]}")
        return {"ok": True, "out": str(out), "duration": dur_clamped, "seed": seed, "model": STABLE_AUDIO_MODEL}
    finally:
        script_path.unlink(missing_ok=True)


def image_to_glb(
    image_path: str | Path,
    out_glb: str | Path,
    *,
    backend: str = "auto",
) -> dict[str, Any]:
    """Convert a 2D concept image into a `.glb` 3D mesh via TripoSR (local GPU) or ZeroGPU fallback."""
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
        "No ready local Image-to-3D backend found for `.glb` export. "
        f"Expected TripoSR at {triposr_dir} with `.venv_ai`."
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ai_bridge.py",
        description="kinearc shared local AI status, GPU lock, Image-to-GLB, and Tier-2 SFX bridge.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_st = sub.add_parser("status", help="Inspect shared local AI venv, GPU VRAM, bpy OPTIX, and backends.")
    p_st.add_argument("--json", action="store_true", help="Print JSON diagnostics")

    p_sfx = sub.add_parser("sfx-ai", help="Generate a 44.1 kHz stereo SFX WAV via Stable Audio Open 1.0.")
    p_sfx.add_argument("--prompt", required=True, help="Text description of sound effect")
    p_sfx.add_argument("--out", required=True, help="Output WAV path")
    p_sfx.add_argument("--duration", type=float, default=3.0, help="Duration in seconds (0.5..45)")
    p_sfx.add_argument("--seed", type=int, default=42, help="Deterministic RNG seed")
    p_sfx.add_argument("--steps", type=int, default=40, help="Diffusion steps (default 40)")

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
        return 0
    if args.command == "sfx-ai":
        res = generate_sfx_tier2(args.prompt, args.out, duration=args.duration, seed=args.seed, steps=args.steps)
        print(json.dumps(res, indent=2))
        return 0
    if args.command == "image-to-3d":
        res = image_to_glb(args.image, args.out, backend=args.backend)
        print(json.dumps(res, indent=2))
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
