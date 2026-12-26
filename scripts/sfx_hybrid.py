#!/usr/bin/env python3
"""
sfx_hybrid.py - Sound effects that follow the chords of the song: synth notes layered with dry recordings and grains.

    kinearc sfx-hybrid sounds.json --out_dir out/sfx
    kinearc sfx-balance --song song.wav --cues out/sfx/cues.json --out_dir out/mix

sounds.json:
{"chords": [[0, [64, 67, 71, 74]], [3.7, [67, 71, 74, 79]]],
 "sounds": [
  {"time": 0.5, "sound": "nudge", "pan": 0.1, "layers": [
    {"tone": "pluck", "step": 0, "gain": 0.75},
    {"file": "knock.wav", "hit": 0, "length": 0.12, "gain": 0.6}]},
  {"time": 1.7, "sound": "stream", "layers": [{"grains": ["tap.wav", "knock.wav"], "count": 70, "length": 0.4}]}]}

tone     "pluck", "bell", "pop", or an object of Surge XT settings. "step" counts through the chord that sounds at "time",
         "octave" shifts it, "note" gives a MIDI note instead. A list of notes with "spread" seconds makes a run.
file     a recording; "hit" picks which hit inside it, so repeats differ.
grains   many tiny hits that get denser until they land at the end of "length", for things that stream or gather.
Every layer takes gain, length, highpass (Hz) and bright (dB above 4.5 kHz). Mark the few hits that carry the picture "main".

Tones need `pip install pedalboard` and the free Surge XT; set KINEARC_SYNTH if it is not in a usual place. The first tone takes
about half a minute, later ones come from the cache. Files and grains work without it.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys

import numpy as np

import ear_check as ear

SR = ear.SR
TONES: dict[str, dict] = {
    "pluck": {"a_osc_1_type": "Wavetable", "a_osc_1_unison_voices": "2 voices", "a_osc_1_unison_detune": 5.0, "a_filter_1_type": "LP 24 dB", "a_filter_1_cutoff": 840.0, "a_filter_1_resonance": 10.0, "a_filter_1_feg_mod_amount": 38.0, "a_filter_eg_decay": 48.0, "a_filter_eg_sustain": 0.0, "a_amp_eg_attack": 3.9, "a_amp_eg_decay": 95.0, "a_amp_eg_sustain": 0.0, "a_amp_eg_release": 35.0},
    "bell": {"a_osc_1_type": "FM3", "a_fm_depth": -12.0, "a_filter_1_type": "LP 12 dB", "a_filter_1_cutoff": 3600.0, "a_amp_eg_attack": 3.9, "a_amp_eg_decay": 240.0, "a_amp_eg_sustain": 0.0, "a_amp_eg_release": 120.0},
    "pop": {"a_osc_1_type": "Sine", "a_filter_1_type": "LP 24 dB", "a_filter_1_cutoff": 960.0, "a_filter_1_feg_mod_amount": 30.0, "a_filter_eg_decay": 24.0, "a_amp_eg_attack": 3.9, "a_amp_eg_decay": 55.0, "a_amp_eg_sustain": 0.0, "a_amp_eg_release": 20.0},
}
LENGTH = {"pluck": 0.17, "bell": 0.35, "pop": 0.12}
PLACES = (
    r"C:\Program Files\Common Files\VST3\Surge Synth Team\Surge XT.vst3\Contents\x86_64-win\Surge XT.vst3",
    "/Library/Audio/Plug-Ins/VST3/Surge XT.vst3",
    "/usr/lib/vst3/Surge XT.vst3",
    "~/.vst3/Surge XT.vst3",
)


def unit(x: np.ndarray) -> np.ndarray:
    return x / max(float(np.abs(x).max()), 1e-9)


def shape(x: np.ndarray, length: float) -> np.ndarray:
    """Cut to length with a clean start, a firmer first 10 ms and a short fade."""
    n = max(256, int(length * SR))
    x = np.pad(x, ((0, max(0, n - len(x))), (0, 0)))[:n].copy()
    x[:32] *= np.linspace(0, 1, 32)[:, None]
    x *= (1 + (10 ** (3.5 / 20) - 1) * np.exp(-np.arange(n) / SR / 0.011))[:, None]
    fade = min(int(0.03 * SR), n // 2)
    x[-fade:] *= np.linspace(1, 0, fade)[:, None]
    return unit(x)


def tilt(x: np.ndarray, highpass: float | None, bright: float) -> np.ndarray:
    if not highpass and not bright:
        return x
    size = len(x) + 4096
    f = np.maximum(np.fft.rfftfreq(size, 1 / SR), 1.0)
    curve = np.ones(len(f))
    if highpass:
        curve /= np.sqrt(1 + (highpass / f) ** 4)
    if bright:
        curve *= 1 + (10 ** (bright / 20) - 1) / (1 + (4500 / f) ** 2)
    return unit(np.fft.irfft(np.fft.rfft(x, size, axis=0) * curve[:, None], size, axis=0)[: len(x)])


class Synth:
    """Surge XT, loaded once and only when a note is not in the cache."""

    def __init__(self, cache: Path):
        self.cache, self.plugin, self.start = cache, None, None

    def _load(self) -> None:
        try:
            import pedalboard
        except ImportError as e:
            raise RuntimeError("Tones need pedalboard: pip install pedalboard") from e
        places = [os.environ["KINEARC_SYNTH"]] if os.environ.get("KINEARC_SYNTH") else PLACES
        found = next((p for p in (Path(q).expanduser() for q in places) if p.exists()), None)
        if found is None:
            raise RuntimeError("Surge XT was not found. Install it from surge-synthesizer.github.io or set KINEARC_SYNTH to its .vst3 file.")
        self.plugin = pedalboard.load_plugin(str(found))
        self.start = self.plugin.raw_state

    def _set(self, key: str, value: str | float) -> None:
        if key not in self.plugin.parameters:
            raise ValueError(f"Surge XT has no setting named {key}.")
        choices = self.plugin.parameters[key].valid_values
        if isinstance(value, str):
            hit = next((c for c in choices if str(c).lower().startswith(value.lower())), None)
            if hit is None:
                raise ValueError(f"{key} cannot be {value!r}. Choices: {[str(c) for c in choices[:20]]}")
        else:
            numbers = [(abs(float(m[0]) - value), c) for c in choices if (m := re.match(r"-?[\d.]+", str(c)))]
            if not numbers:
                raise ValueError(f"{key} takes one of {[str(c) for c in choices[:20]]}")
            hit = min(numbers, key=lambda q: q[0])[1]
        setattr(self.plugin, key, hit)

    def note(self, settings: dict, midi: int, length: float) -> np.ndarray:
        key = hashlib.md5(json.dumps([settings, midi, round(length, 4)], sort_keys=True).encode()).hexdigest()
        kept = self.cache / f"{key}.npy"
        if kept.exists():
            return np.load(kept)
        if self.plugin is None:
            self._load()
        self.plugin.raw_state = self.start
        for k, v in settings.items():
            self._set(k, v)
        # New settings take effect a moment after loading, so the note starts at 0.5 s and the lead is cut off.
        events = [(bytes([0x90, midi, 112]), 0.5), (bytes([0x80, midi, 0]), 0.5 + min(length * 0.55, 0.12))]
        x = self.plugin(events, duration=0.6 + length, sample_rate=float(SR)).T.astype(float)[SR // 2 :]
        if np.abs(x[: int(length * SR)]).max() < 1e-3:
            raise RuntimeError(f"The synth stayed silent on note {midi}. Check the settings of this tone.")
        self.cache.mkdir(parents=True, exist_ok=True)
        np.save(kept, x)
        return x


def recording(path: Path, hit: int, length: float) -> np.ndarray:
    x = ear.load(path)
    env = np.convolve(np.abs(x).max(1), np.ones(96) / 96, "same")
    if env.max() < 1e-4:
        raise ValueError(f"Recording is silent: {path}")
    loud = env > 0.3 * env.max()
    starts: list[int] = []
    for s in np.flatnonzero(loud[1:] & ~loud[:-1]):
        if not starts or s - starts[-1] > 0.11 * SR:
            starts.append(int(s))
    a = max(0, (starts or [0])[hit % max(1, len(starts))] - 60)
    return shape(x[a:], min(length, (len(x) - a) / SR))


def grains(files: list[Path], length: float, count: int, gather: float, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    bank = [recording(f, k, 0.03) for f in files for k in range(4)]
    out = np.zeros((int((length + 0.05) * SR), 2))
    for t in np.clip(rng.beta(1 + 3 * gather, 1 + 3 * (1 - gather), count), 0, 1) * length:
        g = bank[rng.integers(len(bank))]
        faster = rng.uniform(1.5, 2.6)
        at = np.arange(int(len(g) / faster)) * faster
        g = np.stack([np.interp(at, np.arange(len(g)), g[:, c]) for c in (0, 1)], 1)
        i, pan = int(t * SR), rng.uniform(-0.6, 0.6)
        g = g[: len(out) - i] * rng.uniform(0.3, 1) * (0.35 + 0.65 * t / length) * [1 - max(pan, 0), 1 + min(pan, 0)]
        out[i : i + len(g)] += g
    return unit(out)


def layer_sound(layer: dict, time: float, chords: list, base: Path, synth: Synth, seed: int) -> np.ndarray:
    kinds = [k for k in ("tone", "file", "grains") if k in layer]
    if len(kinds) != 1:
        raise ValueError(f"A layer needs exactly one of tone, file or grains: {layer}")
    if kinds[0] == "file":
        x = recording(base / layer["file"], int(layer.get("hit", 0)), float(layer.get("length", 0.12)))
    elif kinds[0] == "grains":
        x = grains([base / f for f in layer["grains"]], float(layer.get("length", 0.4)), int(layer.get("count", 70)), float(layer.get("gather", 0.75)), seed)
        layer = {"highpass": 500, **layer}
    else:
        tone = layer["tone"]
        if isinstance(tone, str) and tone not in TONES:
            raise ValueError(f"Unknown tone {tone!r}. Use {', '.join(TONES)} or an object of settings.")
        settings, length = (TONES[tone], LENGTH[tone]) if isinstance(tone, str) else (tone, 0.2)
        length = float(layer.get("length", length))
        if "note" in layer:
            notes = layer["note"] if isinstance(layer["note"], list) else [layer["note"]]
        else:
            chord = [c for start, c in chords if start <= time][-1:]
            if not chord:
                raise ValueError(f'No chord sounds at {time} s. Add "chords" or give the layer a "note".')
            step = int(layer.get("step", 0))
            notes = [chord[0][step % len(chord[0])] + 12 * (step // len(chord[0]) + int(layer.get("octave", 0)))]
        gap = int(float(layer.get("spread", 0.045)) * SR)
        parts = [shape(synth.note(settings, int(n), length), length) * 0.9**i for i, n in enumerate(notes)]
        x = np.zeros((len(parts[0]) + gap * (len(parts) - 1), 2))
        for i, p in enumerate(parts):
            x[i * gap : i * gap + len(p)] += p
    return tilt(unit(x), layer.get("highpass"), float(layer.get("bright", 0)))


def build(spec_path: str | Path, out_dir: str | Path) -> dict:
    spec_path, out = Path(spec_path), Path(out_dir)
    spec = json.loads(spec_path.read_text(encoding="utf-8-sig"))
    if not spec.get("sounds"):
        raise ValueError(f'{spec_path}: "sounds" is empty.')
    chords = sorted(spec.get("chords", []), key=lambda c: c[0])
    synth = Synth(out / ".tones")
    out.mkdir(parents=True, exist_ok=True)
    cues = []
    for i, s in enumerate(sorted(spec["sounds"], key=lambda s: s["time"])):
        time = float(s["time"])
        parts = [float(q.get("gain", 1)) * layer_sound(q, time, chords, spec_path.parent, synth, 1000 * i + k) for k, q in enumerate(s["layers"])]
        x = np.zeros((max(map(len, parts)), 2))
        for p in parts:
            x[: len(p)] += p
        name = f"{i:02d}_{re.sub(r'[^a-z0-9]+', '_', s['sound'].lower()).strip('_')}.wav"
        ear.save(out / name, unit(x) * 0.7)
        cues.append({"file": name, "time": time, "volume": 0.5, "sound": s["sound"], "pan": float(s.get("pan", 0)), **({"main": True} if s.get("main") else {})})
    (out / "cues.json").write_text(json.dumps(cues, indent=1), encoding="utf-8")
    return {"cues": str(out / "cues.json"), "sounds": len(cues), "main": sum("main" in c for c in cues)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="kinearc sfx-hybrid", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sounds")
    ap.add_argument("--out_dir", required=True)
    a = ap.parse_args(argv)
    try:
        print(json.dumps(build(a.sounds, a.out_dir)))
    except (ValueError, RuntimeError, FileNotFoundError) as e:
        print(f"sfx-hybrid: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
