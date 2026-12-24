#!/usr/bin/env python3
"""
bgm_forge.py — Copyright-Free Procedural Mood BGM & Local AI Music Bridge for kinearc.

Provides two tiers:
  - `synth` (Tier 1, 0 VRAM, instant, 100% MIT original):
      Generates bar-locked, seamlessly looping 48 kHz stereo BGM tracks tailored for short-form
      explainers across 5 moods: `tension`, `mystery`, `science`, `cinema`, `upbeat`.
  - `ai` (Tier 2, the optional `local-ai-forge` skill):
      ACE Music on this PC (8 GB VRAM) or on a Google Colab GPU, looped on bar boundaries.
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import sys
import tempfile
import wave
from pathlib import Path
from typing import Any

import numpy as np

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import ai_bridge  # noqa: E402
import local_ai_forge  # noqa: E402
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


def generate_ai_bgm(
    prompt: str,
    out_path: str | Path,
    *,
    where: str = "pc",
    bpm: float = 116.0,
    bars: int = 8,
    key: str = "",
    seed: int = 42,
    loop: bool = True,
) -> dict[str, Any]:
    """Generate an instrumental track with the local-ai-forge skill, on this PC or on Colab."""
    out_p = Path(out_path).resolve()
    out_p.parent.mkdir(parents=True, exist_ok=True)
    target_dur = max(12.0, min(90.0, (60.0 / bpm) * 4.0 * bars + 2.5))
    text = ", ".join(["Instrumental, no vocals. " + prompt, f"{bpm:g} BPM", *([key] if key else [])])
    job = {"name": "bgm", "kind": "music", "prompt": text, "duration": round(target_dur, 2), "seed": seed}
    with tempfile.TemporaryDirectory(prefix="kinearc_bgm_") as tmp:
        res = local_ai_forge.run([job], tmp, where, ai_bridge.get_ai_paths()["lock"])
        raw = Path(tmp) / "bgm_1.wav"
        info = {"ok": True, "backend": res["models"][0], "licence": res["licence"], "bpm": bpm, "bars": bars}
        if loop:
            return {**info, **media_forge.make_seamless_loop(raw, out_p, bpm=bpm, bars=bars, xfade_sec=0.8)}
        shutil.move(raw, out_p)
        return {**info, "out": str(out_p)}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="bgm_forge.py", description="kinearc copyright-free procedural & local AI BGM loop generator.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_s = sub.add_parser("synth", help="Generate an instant bar-locked stereo BGM loop by mood (0 VRAM, MIT).")
    p_s.add_argument("--mood", choices=tuple(MOOD_SPECS), default="tension")
    p_s.add_argument("--out", required=True, help="Output WAV path")
    p_s.add_argument("--bars", type=int, default=8)
    p_s.add_argument("--bpm", type=float, default=None)
    p_s.add_argument("--seed", type=int, default=42)

    p_a = sub.add_parser("ai", help="Generate a bar-looped instrumental track with ACE Music through the local-ai-forge skill.")
    p_a.add_argument("--prompt", required=True)
    p_a.add_argument("--out", required=True)
    p_a.add_argument("--where", choices=("pc", "colab"), default="pc")
    p_a.add_argument("--bpm", type=float, default=116.0)
    p_a.add_argument("--bars", type=int, default=8)
    p_a.add_argument("--key", default="", help="Optional musical key (e.g. 'D Minor', 'C Major')")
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
            where=args.where,
            bpm=args.bpm,
            bars=args.bars,
            key=args.key,
            seed=args.seed,
            loop=not args.no_loop,
        )
    else:
        return 1
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
