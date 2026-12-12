#!/usr/bin/env python3
"""
bgm_forge.py — Copyright-Free Procedural Mood BGM & Local AI Music Bridge for kinearc.

Provides two tiers:
  - `synth` (Tier 1, 0 VRAM, instant, 100% MIT original):
      Generates bar-locked, seamlessly looping 48 kHz stereo BGM tracks tailored for short-form
      explainers across 5 moods: `tension`, `mystery`, `science`, `cinema`, `upbeat`.
  - `ai` (Tier 2, local GPU in configured `KINEARC_AI_DIR` under `gpu_slot.lock`):
      Supports cached `Stable Audio Open 1.0` (auto bar-looped) or optional `ACE-Step-1.5` (MIT, 6-8 GB VRAM).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import wave
from pathlib import Path
from typing import Any

import numpy as np

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import ai_bridge  # noqa: E402
import media_forge  # noqa: E402

SR = 48000

MOOD_SPECS: dict[str, dict[str, Any]] = {
    "tension": {
        "bpm": 116.0,
        "roots": [45, 45, 41, 43],  # A minor suspense
        "chord_intervals": [0, 7, 12, 15],
        "pulse_div": 4,
        "arp": [0, 7, 10, 12],
        "hat_gain": 0.14,
        "pad_gain": 0.24,
        "sub_gain": 0.34,
    },
    "mystery": {
        "bpm": 96.0,
        "roots": [40, 43, 38, 39],  # E minor cinematic noir
        "chord_intervals": [0, 7, 11, 14],
        "pulse_div": 2,
        "arp": [12, 15, 19, 14],
        "hat_gain": 0.08,
        "pad_gain": 0.30,
        "sub_gain": 0.26,
    },
    "science": {
        "bpm": 120.0,
        "roots": [48, 53, 55, 50],  # C major / Lydian curious tech
        "chord_intervals": [0, 7, 12, 16],
        "pulse_div": 4,
        "arp": [12, 16, 19, 24],
        "hat_gain": 0.16,
        "pad_gain": 0.22,
        "sub_gain": 0.24,
    },
    "cinema": {
        "bpm": 102.0,
        "roots": [42, 46, 47, 44],  # Wide warm documentary
        "chord_intervals": [0, 7, 12, 19],
        "pulse_div": 2,
        "arp": [12, 19, 16, 12],
        "hat_gain": 0.06,
        "pad_gain": 0.34,
        "sub_gain": 0.28,
    },
    "upbeat": {
        "bpm": 124.0,
        "roots": [50, 55, 57, 52],  # D energetic explainer
        "chord_intervals": [0, 7, 12, 16],
        "pulse_div": 4,
        "arp": [12, 16, 19, 21],
        "hat_gain": 0.20,
        "pad_gain": 0.20,
        "sub_gain": 0.30,
    },
}


def _midi_hz(note: float) -> float:
    return 440.0 * (2.0 ** ((note - 69.0) / 12.0))


def _lowpass_fft(stereo: np.ndarray, cutoff_hz: float) -> np.ndarray:
    n = len(stereo)
    freqs = np.fft.rfftfreq(n, d=1.0 / SR)
    filt = 1.0 / (1.0 + (freqs / max(60.0, cutoff_hz)) ** 4)
    out = np.empty_like(stereo)
    for ch in range(2):
        out[:, ch] = np.fft.irfft(np.fft.rfft(stereo[:, ch]) * filt, n=n)
    return out


def synthesize_mood_bgm(
    mood: str,
    out_path: str | Path,
    *,
    bars: int = 8,
    bpm: float | None = None,
    seed: int = 42,
) -> dict[str, Any]:
    """Generate a bar-locked, seamlessly looping 48 kHz stereo mood BGM WAV (0 VRAM, MIT original)."""
    key = mood.strip().lower()
    if key not in MOOD_SPECS:
        raise ValueError(f"Unknown BGM mood {mood!r}. Choose from {tuple(MOOD_SPECS)}")
    spec = MOOD_SPECS[key]
    eff_bpm = float(bpm or spec["bpm"])
    beat_s = 60.0 / eff_bpm
    bar_s = beat_s * 4.0
    total_s = bar_s * max(2, int(bars))
    n = int(round(total_s * SR))
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(seed)

    roots = spec["roots"]
    chord_ivs = spec["chord_intervals"]
    arp_ivs = spec["arp"]
    pulse_div = int(spec["pulse_div"])

    left = np.zeros(n, dtype=np.float64)
    right = np.zeros(n, dtype=np.float64)

    # 1. Warm detuned chord pad (bar-by-bar harmonic progression)
    for b_idx in range(max(2, int(bars))):
        i0 = int(round(b_idx * bar_s * SR))
        i1 = min(n, int(round((b_idx + 1) * bar_s * SR)))
        if i1 <= i0:
            continue
        seg_t = np.arange(i1 - i0, dtype=np.float64) / SR
        env = np.sin(np.linspace(0.0, math.pi, i1 - i0)) ** 0.55
        root = roots[b_idx % len(roots)]
        pad_l = np.zeros(i1 - i0, dtype=np.float64)
        pad_r = np.zeros(i1 - i0, dtype=np.float64)
        for iv in chord_ivs:
            f = _midi_hz(root + iv)
            pad_l += np.sin(2.0 * math.pi * f * 0.997 * seg_t) * 0.25
            pad_r += np.sin(2.0 * math.pi * f * 1.003 * seg_t) * 0.25
            pad_l += np.sin(2.0 * math.pi * f * 2.0 * seg_t) * 0.06
            pad_r += np.sin(2.0 * math.pi * f * 2.0 * seg_t) * 0.06
        left[i0:i1] += pad_l * env * spec["pad_gain"]
        right[i0:i1] += pad_r * env * spec["pad_gain"]

        # 2. Rhythmic sub bass pulse + plucky arpeggio steps
        steps_per_bar = 4 * pulse_div
        step_s = bar_s / steps_per_bar
        for st in range(steps_per_bar):
            s0 = i0 + int(round(st * step_s * SR))
            s_len = min(n - s0, int(round(step_s * 0.92 * SR)))
            if s_len <= 16:
                continue
            lt = np.arange(s_len, dtype=np.float64) / SR
            # Sub pulse on strong beats
            if st % pulse_div == 0:
                f_sub = _midi_hz(root - 12)
                sub = np.sin(2.0 * math.pi * f_sub * lt) * np.exp(-lt * 5.2) * (1.0 - np.exp(-lt * 180.0))
                left[s0 : s0 + s_len] += sub * spec["sub_gain"]
                right[s0 : s0 + s_len] += sub * spec["sub_gain"]

            # Pluck / mallet arpeggio note
            if st % 2 == 0 or key in ("science", "upbeat"):
                note_midi = root + 12 + arp_ivs[(st + b_idx) % len(arp_ivs)]
                f_arp = _midi_hz(note_midi)
                pluck = (np.sin(2.0 * math.pi * f_arp * lt) + 0.35 * np.sin(4.0 * math.pi * f_arp * lt)) * np.exp(-lt * 11.5)
                pan = 0.5 + 0.28 * math.sin((st + b_idx) * 1.3)
                left[s0 : s0 + s_len] += pluck * 0.16 * (1.0 - pan * 0.5)
                right[s0 : s0 + s_len] += pluck * 0.16 * (0.5 + pan * 0.5)

            # Soft crisp hi-hat / tick for forward short-form momentum
            if st % 2 == 1 and spec["hat_gain"] > 0:
                h_len = min(s_len, int(0.055 * SR))
                ht = np.arange(h_len, dtype=np.float64) / SR
                noise = rng.standard_normal(h_len)
                noise = noise - np.convolve(noise, np.ones(5) / 5.0, mode="same")
                hat = noise * np.exp(-ht * 85.0) * spec["hat_gain"]
                left[s0 : s0 + h_len] += hat * 0.9
                right[s0 : s0 + h_len] += hat * 1.1

    stereo = np.column_stack((left, right))
    # Gentle low-pass glue so BGM sits comfortably beneath voiceover frequencies
    stereo = _lowpass_fft(stereo, 6200.0 if key in ("mystery", "cinema") else 9200.0)

    # Micro crossfade at boundaries for click-free infinite loop
    xf = min(n // 16, int(0.03 * SR))
    if xf > 4:
        ramp = np.linspace(0.0, 1.0, xf)[:, None]
        stereo[:xf] *= ramp
        stereo[-xf:] *= ramp[::-1]

    peak = float(np.abs(stereo).max()) or 1.0
    stereo = np.tanh((stereo / peak) * 1.15) * 0.78

    out_p = Path(out_path).resolve()
    out_p.parent.mkdir(parents=True, exist_ok=True)
    pcm = (np.clip(stereo, -1.0, 1.0) * 32767.0).astype("<i2")
    with wave.open(str(out_p), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())

    return {
        "ok": True,
        "mood": key,
        "bpm": eff_bpm,
        "bars": int(bars),
        "duration_s": round(n / float(SR), 3),
        "out": str(out_p),
    }


ACESTEP_RUNNER = r"""
import json, os, sys, shutil
spec = json.load(open(sys.argv[1], encoding="utf-8"))
root = spec["repo"]
sys.path.insert(0, root)
os.chdir(root)
from acestep.handler import AceStepHandler
from acestep.inference import GenerationParams, GenerationConfig, generate_music

h = AceStepHandler()
msg, ok = h.initialize_service(
    project_root=root,
    config_path=spec.get("model", "acestep-v15-turbo"),
    device="auto",
    offload_to_cpu=spec.get("offload", True),
)
if not ok:
    print("@@ERROR@@" + str(msg))
    sys.exit(2)

tmp = spec["tmp_dir"]
os.makedirs(tmp, exist_ok=True)
p = GenerationParams(
    task_type="text2music",
    caption=spec["prompt"],
    lyrics="[Instrumental]",
    instrumental=True,
    bpm=int(round(float(spec["bpm"]))) if spec.get("bpm") else None,
    keyscale=spec.get("key", ""),
    timesignature="4",
    duration=float(spec["duration"]),
    inference_steps=int(spec.get("steps", 8)),
    seed=int(spec.get("seed", 42)),
    thinking=False,
    use_cot_metas=False,
    use_cot_caption=False,
    use_cot_language=False,
)
c = GenerationConfig(batch_size=1, use_random_seed=False, seeds=[int(spec.get("seed", 42))], audio_format="wav")
r = generate_music(h, None, p, c, save_dir=tmp)
if not r.success or not r.audios:
    print("@@ERROR@@" + str(getattr(r, "error", "empty audio")))
    sys.exit(3)
src = r.audios[0].get("path") or r.audios[0].get("audio_path")
shutil.move(src, spec["out_wav"])
shutil.rmtree(tmp, ignore_errors=True)
print("@@OK@@" + spec["out_wav"])
"""


def find_acestep() -> dict[str, Any]:
    paths = ai_bridge.get_ai_paths()
    repo = paths["repos"] / "ACE-Step-1.5"
    py = repo / ".venv" / "Scripts" / "python.exe"
    if not py.is_file():
        py = repo / ".venv" / "bin" / "python"
    return {"repo": repo, "python": py, "ready": repo.is_dir() and py.is_file()}


def generate_ai_bgm(
    prompt: str,
    out_path: str | Path,
    *,
    backend: str = "auto",
    bpm: float = 116.0,
    bars: int = 8,
    key: str = "",
    steps: int = 8,
    seed: int = 42,
    loop: bool = True,
) -> dict[str, Any]:
    """Generate a local AI instrumental track via installed ACE-Step-1.5 (preferred) or cached Stable Audio Open 1.0."""
    acestep = find_acestep()
    out_p = Path(out_path).resolve()
    out_p.parent.mkdir(parents=True, exist_ok=True)
    target_dur = max(12.0, min(90.0, (60.0 / bpm) * 4.0 * bars + 2.5))

    use_acestep = backend == "acestep" or (backend == "auto" and acestep["ready"])
    if use_acestep:
        if not acestep["ready"]:
            return {
                "ok": False,
                "backend": "acestep",
                "installed": False,
                "install_guide": [
                    f"git clone https://github.com/ACE-Step/ACE-Step-1.5.git \"{acestep['repo']}\"",
                    f"cd \"{acestep['repo']}\" && uv sync",
                ],
            }
        raw_wav = out_p.with_name(out_p.stem + "_raw.wav") if loop else out_p
        tmp_dir = out_p.parent / f"_acestep_tmp_{out_p.stem}"
        spec_p = out_p.parent / f"_acestep_spec_{out_p.stem}.json"
        runner_p = out_p.parent / f"_acestep_runner_{out_p.stem}.py"
        spec_p.write_text(
            json.dumps(
                {
                    "repo": str(acestep["repo"]),
                    "prompt": prompt,
                    "bpm": bpm,
                    "key": key,
                    "duration": round(target_dur, 2),
                    "steps": int(steps),
                    "seed": int(seed),
                    "tmp_dir": str(tmp_dir),
                    "out_wav": str(raw_wav),
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        runner_p.write_text(ACESTEP_RUNNER, encoding="utf-8")
        try:
            proc = ai_bridge.run_isolated_gpu_job(
                [str(acestep["python"]), str(runner_p), str(spec_p)],
                min_free_vram_mb=3500,
                cwd=acestep["repo"],
                timeout_sec=600.0,
            )
            if proc.returncode != 0 or not raw_wav.is_file():
                errs = [ln for ln in proc.stdout.splitlines() if ln.startswith("@@ERROR@@")]
                raise RuntimeError(f"ACE-Step-1.5 failed: {errs[-1] if errs else proc.stderr[-600:]}")
        finally:
            spec_p.unlink(missing_ok=True)
            runner_p.unlink(missing_ok=True)
        if loop:
            loop_res = media_forge.make_seamless_loop(raw_wav, out_p, bpm=bpm, bars=bars, xfade_sec=0.8)
            raw_wav.unlink(missing_ok=True)
            return {"ok": True, "backend": "acestep_1.5", "bpm": bpm, "bars": bars, **loop_res}
        return {"ok": True, "backend": "acestep_1.5", "bpm": bpm, "bars": bars, "out": str(out_p)}

    # Fallback: Cached Stable Audio Open 1.0 + bar-snapped seamless loop
    raw_wav = out_p.with_name(out_p.stem + "_raw.wav")
    sa_dur = min(44.0, target_dur)
    ai_bridge.generate_sfx_tier2(
        f"instrumental background music, {prompt}, {int(bpm)} BPM, clean production, no vocals, no speech",
        raw_wav,
        duration=sa_dur,
        seed=seed,
        negative_prompt="vocals, singing, speech, talking, low quality, distorted, harsh noise",
        steps=45,
    )
    loop_res = media_forge.make_seamless_loop(raw_wav, out_p, bpm=bpm, bars=bars, xfade_sec=0.8)
    raw_wav.unlink(missing_ok=True)
    return {"ok": True, "backend": "stable_audio_loop", "bpm": bpm, "bars": bars, **loop_res}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="bgm_forge.py", description="kinearc copyright-free procedural & local AI BGM loop generator.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_s = sub.add_parser("synth", help="Generate an instant bar-locked stereo BGM loop by mood (0 VRAM, MIT).")
    p_s.add_argument("--mood", choices=tuple(MOOD_SPECS), default="tension")
    p_s.add_argument("--out", required=True, help="Output WAV path")
    p_s.add_argument("--bars", type=int, default=8)
    p_s.add_argument("--bpm", type=float, default=None)
    p_s.add_argument("--seed", type=int, default=42)

    p_a = sub.add_parser("ai", help="Generate a bar-looped instrumental track via installed ACE-Step-1.5 or Stable Audio Open.")
    p_a.add_argument("--prompt", required=True)
    p_a.add_argument("--out", required=True)
    p_a.add_argument("--backend", choices=("auto", "stable_audio", "acestep"), default="auto")
    p_a.add_argument("--bpm", type=float, default=116.0)
    p_a.add_argument("--bars", type=int, default=8)
    p_a.add_argument("--key", default="", help="Optional musical key (e.g. 'D Minor', 'C Major') for ACE-Step-1.5")
    p_a.add_argument("--steps", type=int, default=8, help="ACE-Step-1.5 turbo inference steps (default 8)")
    p_a.add_argument("--no-loop", action="store_true", help="Keep full raw AI track without bar-snapped crossfade loop")
    p_a.add_argument("--seed", type=int, default=42)

    sub.add_parser("moods", help="List built-in procedural BGM moods.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "moods":
        print(json.dumps({k: {"bpm": v["bpm"]} for k, v in MOOD_SPECS.items()}, indent=2))
        return 0
    if args.command == "synth":
        res = synthesize_mood_bgm(args.mood, args.out, bars=args.bars, bpm=args.bpm, seed=args.seed)
    elif args.command == "ai":
        res = generate_ai_bgm(
            args.prompt,
            args.out,
            backend=args.backend,
            bpm=args.bpm,
            bars=args.bars,
            key=args.key,
            steps=args.steps,
            seed=args.seed,
            loop=not args.no_loop,
        )
    else:
        return 1
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
