#!/usr/bin/env python3
"""
song_forge.py - Write a song as a score and render it with code-made instruments.

    kinearc song build score.json --out_dir out/song [--match ref.wav]
    kinearc song example score.json

Writes song.wav, stems/, hits.json (for `kinearc beat-sync` and the scene) notes.json (for `kinearc ear overlap`)
and song_sources.json. These instruments are the fallback, so `kinearc song-check` asks for a reason in "other_way".

Score: {"bpm": 120, "beats": 32, "seed": 7, "gains": {...}, "samples": {"clap": "clap.wav"}, "tracks": {...}}
Positions and lengths are in beats, pitches are MIDI numbers.
  bass, lead  [beat, length, note, end_note?, gain?, pan?]
  chord       [beat, length, [notes], gain?]
  kick, clap, hat   [beat, gain?]
  drop        [beat, note, gain?, pan?]
  riser       [beat, length, gain?, "up"|"down"?]
A track item can also repeat a phrase: {"loop": [...], "from": 8, "every": 4, "times": 4, "transpose": [0, -4, 3, -2]}
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import numpy as np

import ear_check
from ear_check import SR, band_power, db, load, save

TRACKS = ("bass", "kick", "clap", "hat", "lead", "chord", "drop", "riser")
GAINS = {"bass": 0.62, "kick": 0.75, "clap": 0.6, "hat": 0.3, "lead": 0.34, "chord": 0.24, "drop": 0.16, "riser": 0.11}
SENDS = {"lead": 0.3, "drop": 0.6, "clap": 0.08, "chord": 0.2}
PITCHED = {"bass": (2, 3), "lead": (2, 3), "chord": (2,), "drop": (1,)}

EXAMPLE = {
    "bpm": 120,
    "beats": 24,
    "tracks": {
        "drop": [[0, 88, 0.6, 0.3], [0.25, 91, 0.6, 0.1], [0.625, 93, 0.7, -0.2]],
        "lead": [[1, 0.6, 76, None, 0.7], [1.75, 0.6, 72, None, 0.7], [2.5, 1.0, 74, 71, 0.7], {"loop": [[0, 0.6, 74], [0.75, 0.6, 72], [1.5, 0.8, 69, 67], [2.5, 1.1, 64]], "from": 8, "every": 4, "times": 3, "transpose": [0, 3, -2]}],
        "kick": [[4, 0.9], {"loop": [[0], [1.5], [3.25, 0.9]], "from": 8, "every": 4, "times": 3}, [20, 1.2]],
        "bass": [[4, 2.8, 33, 28], {"loop": [[0, 1.4, 33], [1.5, 0.45, 45, None, 0.7], [2.5, 1.35, 33]], "from": 8, "every": 4, "times": 3, "transpose": [0, -4, 3]}, [20, 3.5, 33, 21, 1.1]],
        "hat": [{"loop": [[0.5], [0.75, 0.55], [1.25, 0.75], [1.75], [2.75, 0.75], [3.5]], "from": 8, "every": 4, "times": 3}],
        "clap": [{"loop": [[2]], "from": 8, "every": 4, "times": 3}, [20, 0.8]],
        "chord": [[7, 0.6, [57, 64, 67], 0.6], [19.5, 0.35, [57, 64, 69], 0.7], [20, 2.4, [57, 64, 69, 72], 0.8]],
        "riser": [[6.6, 1.3, 0.5], [19, 0.95, 0.5], [20, 4, 0.6, "down"]],
    },
}


def hz(m):
    return 440 * 2 ** ((np.asarray(m, float) - 69) / 12)


def ramp(t: np.ndarray, a: float = 0.002, r: float = 0.03) -> np.ndarray:
    return np.clip(t / a, 0, 1) * np.clip((t[-1] - t) / r, 0, 1)


def phase(f: np.ndarray) -> np.ndarray:
    return 2 * np.pi * np.cumsum(f) / SR


def tone(x: np.ndarray, lo: float | None = None, hi: float | None = None) -> np.ndarray:
    """Gentle zero-phase filter, 12 dB per octave on each side."""
    f = np.fft.rfftfreq(len(x), 1 / SR) + 1e-6
    h = np.ones_like(f)
    if lo:
        h /= 1 + (lo / f) ** 2
    if hi:
        h /= 1 + (f / hi) ** 2
    return np.fft.irfft(np.fft.rfft(x, axis=0) * (h[:, None] if x.ndim > 1 else h), len(x), axis=0)


def convolve(x: np.ndarray, ir: np.ndarray) -> np.ndarray:
    n = len(x) + len(ir)
    return np.fft.irfft(np.fft.rfft(x, n, axis=0) * np.fft.rfft(ir, n, axis=0), n, axis=0)[: len(x)]


def bass(t, d, a, b):
    m = a + (b - a) * np.clip((t / d - 0.55) / 0.45, 0, 1) ** 1.5
    p = phase(hz(m) * (1 + 2.2 * np.exp(-t / 0.012)))
    amps = (1, 0.34, 0.27, 0.28, 0.11, 0.1, 0.05, 0.03)
    x = sum(h * np.sin((k + 1) * p + 0.4 * k) * np.exp(-t * k * 0.55) for k, h in enumerate(amps))
    return np.tanh(1.25 * x * (0.72 + 0.28 * np.exp(-t / 0.12)) * ramp(t, 0.002, 0.035))


def lead(t, d, a, b):
    p = phase(hz(a + (b - a) * np.clip(t / d, 0, 1) - 1.3 * np.exp(-t / 0.016)))
    env = (0.5 + 0.5 * np.exp(-t / 0.09)) * ramp(t, 0.0015, 0.05)
    x = np.sin(p) + 0.22 * np.sin(2 * p + 0.5) * np.exp(-t / 0.2) + 0.16 * np.sin(3 * p) * np.exp(-t / 0.09) + 0.05 * np.sin(5 * p) * np.exp(-t / 0.04)
    knock = np.sin(2 * np.pi * hz(a + 24.3) * t) * np.exp(-t / 0.018) * 0.12
    return np.tanh(1.3 * env * x) * 0.6 + knock * ramp(t)


def chord(t, ns):
    o = np.zeros((len(t), 2))
    for i, n in enumerate(ns):
        for s, cents in ((0, -0.05), (1, 0.05)):
            p = 2 * np.pi * hz(n + cents) * t + i
            o[:, s] += sum(np.sin(k * p + 0.6 * k) / k**1.15 * np.exp(-t * k * 1.6) for k in range(1, 12))
    return np.tanh(0.45 * o) * ramp(t, 0.002, 0.03)[:, None]


def kick(t, rng):
    x = np.tanh(1.7 * np.sin(phase(50 + 110 * np.exp(-t / 0.028) + 620 * np.exp(-t / 0.0045))) * np.exp(-t / 0.085)) * ramp(t, 0.0006, 0.04)
    return x + 0.12 * tone(rng.standard_normal(len(t)), 1800, 9000) * np.exp(-t / 0.004)


def clap(t, rng):
    env = sum(np.where(t >= s, np.exp(-np.maximum(t - s, 0) / c), 0) for s, c in ((0, 0.004), (0.011, 0.004), (0.021, 0.045)))
    x = tone(rng.standard_normal((len(t), 2)), 900, 6500) * env[:, None]
    x = x.mean(1)[:, None] * 0.75 + x * 0.25
    return x / np.abs(x).max()


def hat(t, rng):
    x = tone(rng.standard_normal(len(t)), 7000, 15000) * np.exp(-t / 0.012) * ramp(t, 0.0004, 0.01)
    return x / np.abs(x).max()


def sample(path: Path, seconds: float) -> np.ndarray:
    x = load(path)
    m = np.abs(x).max(1)
    x = x[max(0, int(np.argmax(m > 0.25 * m.max())) - 40) :][: int(seconds * SR)].copy()
    x *= np.clip((len(x) - np.arange(len(x))) / (0.03 * SR), 0, 1)[:, None]
    return x / np.abs(x).max()


def expand(track: str, items: list) -> list[list]:
    """Turn loops into plain events."""
    out = []
    for it in items:
        if not isinstance(it, dict):
            out.append(list(it))
            continue
        shift = it.get("transpose", 0)
        for r in range(int(it.get("times", 1))):
            tr = shift[r % len(shift)] if isinstance(shift, list) else shift
            for e in it["loop"]:
                e = [e[0] + it.get("from", 0) + r * it.get("every", 4), *e[1:]]
                for i in PITCHED.get(track, ()):
                    if i < len(e) and e[i] is not None:
                        e[i] = [n + tr for n in e[i]] if isinstance(e[i], list) else e[i] + tr
                out.append(e)
    return sorted(out, key=lambda e: e[0])


def _opt(e: list, i: int, default):
    return e[i] if i < len(e) and e[i] is not None else default


def render(score: dict, base: Path = Path(".")) -> tuple[dict[str, np.ndarray], dict, dict]:
    unknown = set(score.get("tracks", {})) - set(TRACKS)
    if unknown or not score.get("tracks"):
        raise ValueError(f"Unknown or missing tracks: {sorted(unknown)}. Use {', '.join(TRACKS)}.")
    beat = 60 / float(score["bpm"])
    n = int(round(float(score["beats"]) * beat * SR))
    rng = np.random.default_rng(int(score.get("seed", 7)))
    bus = {k: np.zeros((n, 2)) for k in TRACKS}
    hits: dict[str, list[float]] = {}
    line: dict[str, list] = {"bass": [], "melody": []}
    shots = {k: sample(base / p, 0.24) for k, p in score.get("samples", {}).items()}
    tt = lambda d: np.arange(max(2, int(d * SR))) / SR

    for track in TRACKS:
        for e in expand(track, score["tracks"].get(track, [])):
            at, gain, pan = e[0] * beat, 1.0, 0.0
            if track in ("bass", "lead"):
                d, a = e[1] * beat, e[2]
                b, gain, pan = _opt(e, 3, a), _opt(e, 4, 1.0), _opt(e, 5, 0.0)
                x = bass(tt(d), d, a, b) if track == "bass" else lead(tt(d + 0.05), d, a, b)
                line["bass" if track == "bass" else "melody"].append([round(at, 3), round(d, 3), a, b])
            elif track == "chord":
                x, gain = chord(tt(e[1] * beat), e[2]), _opt(e, 3, 1.0)
            elif track == "drop":
                t, gain, pan = tt(0.12), _opt(e, 2, 1.0), _opt(e, 3, 0.0)
                x = np.sin(phase(hz(e[1]) * (1 + 0.35 * np.clip(t / 0.05, 0, 1)))) * np.exp(-t / 0.022) * ramp(t)
            elif track == "riser":
                t, gain, up = tt(e[1] * beat), _opt(e, 2, 1.0), _opt(e, 3, "up") == "up"
                u = t / t[-1]
                x = tone(rng.standard_normal((len(t), 2)), 400, 7000) * ((u**2.6 if up else np.exp(-u * 4.2)) * ramp(t, 0.003, 0.02))[:, None]
            else:
                gain = _opt(e, 1, 1.0)
                x = shots[track] if track in shots else {"kick": lambda: kick(tt(0.24), rng), "clap": lambda: clap(tt(0.24), rng), "hat": lambda: hat(tt(0.05), rng)}[track]()
            if x.ndim == 1:
                x = np.stack([x * (1 - max(pan, 0)), x * (1 + min(pan, 0))], 1)
            i = int(round(at * SR))
            if not 0 <= i < n:
                raise ValueError(f"{track} event at beat {e[0]} lies outside the song ({score['beats']} beats).")
            k = min(len(x), n - i)
            bus[track][i : i + k] += gain * x[:k]
            hits.setdefault(track, []).append(round(at, 3))

    env = np.convolve(np.abs(bus["kick"]).max(1), np.ones(240) / 240, "same")
    tail = np.exp(-np.arange(int(0.07 * SR)) / SR / 0.03)
    bus["bass"] *= (1 - 0.6 * np.clip(convolve(env, tail / 600), 0, 1))[:, None]
    gains = GAINS | score.get("gains", {})
    stems = {k: bus[k] * gains[k] for k in TRACKS if np.abs(bus[k]).max() > 0}
    room = tone(rng.standard_normal((int(0.35 * SR), 2)) * np.exp(-np.arange(int(0.35 * SR)) / SR / 0.07)[:, None], 900)
    room /= np.sqrt((room**2).sum(0))
    stems["room"] = 0.5 * convolve(sum((stems[k] * w for k, w in SENDS.items() if k in stems), np.zeros((n, 2))), room)
    return stems, hits, line


def finish(x: np.ndarray, ref: np.ndarray | None = None) -> np.ndarray:
    """Optionally follow the reference's band balance and loudness arc, then limit."""
    n = len(x)
    if ref is not None:
        target = band_power(ref.mean(1) / ref.mean(1).std())
        centres = np.log([np.sqrt(lo * hi) for lo, hi in ear_check.BANDS.values()])
        f = np.log(np.fft.rfftfreq(n, 1 / SR) + 1)
        for _ in range(3):
            now = band_power(x.mean(1) / x.mean(1).std())
            g = np.clip(db(target.mean(1)) - db(now.mean(1)), -4, 5) * 0.7
            x = np.fft.irfft(np.fft.rfft(x, axis=0) * 10 ** (np.interp(f, centres, g) / 20)[:, None], n, axis=0)
        w = np.hanning(241) / np.hanning(241).sum()
        arc = lambda p: db(np.convolve(np.pad(p.sum(0), 120, "edge"), w, "valid"))
        a, b = arc(target), arc(band_power(x.mean(1) / x.mean(1).std()))
        k = min(len(a), len(b))
        x = x * 10 ** (np.interp(np.arange(n) / ear_check.HOP, np.arange(k), np.clip((a[:k] - b[:k]) * 0.6, -4, 4)) / 20)[:, None]
    x = x / (x.std() + 1e-12) * 10 ** (-14.5 / 20)
    return limit(x, 0.84)


def limit(x: np.ndarray, ceiling: float, ms: float = 4.0) -> np.ndarray:
    """Look-ahead limiter: the gain is already down when the peak arrives."""
    k = int(ms * SR / 1000) | 1
    env = np.pad(np.abs(x).max(1), k, "edge")
    peak = np.lib.stride_tricks.sliding_window_view(env, 2 * k + 1).max(1)
    g = np.minimum(1, ceiling / np.maximum(peak, 1e-9))
    w = np.hanning(k + 2)[1:-1]
    return x * np.convolve(np.pad(g, k // 2, "edge"), w / w.sum(), "valid")[:, None]


def build(score_path: str, out_dir: str, match: str | None = None) -> dict:
    path = Path(score_path)
    score = json.loads(path.read_text(encoding="utf-8-sig"))
    stems, hits, line = render(score, path.parent)
    out = Path(out_dir)
    (out / "stems").mkdir(parents=True, exist_ok=True)
    for k, v in stems.items():
        save(out / "stems" / f"{k}.wav", v)
    x = finish(sum(stems.values()), load(match) if match else None)
    x[:24] *= np.linspace(0, 1, 24)[:, None]
    x[-480:] *= np.linspace(1, 0, 480)[:, None]
    save(out / "song.wav", x)
    (out / "hits.json").write_text(json.dumps(hits), encoding="utf-8")
    (out / "notes.json").write_text(json.dumps(line), encoding="utf-8")
    roles = {"kick": "drums", "clap": "drums", "hat": "drums", "lead": "melody", "bass": "bass", "chord": "chords"}
    samples = score.get("samples") or {}
    parts = [{"part": k, "role": roles.get(k, "other"), "layers": [{"from": "one_shot", "file": (path.parent / samples[k]).resolve().as_posix(), "made_with": (score.get("made_with") or {}).get(k)} if k in samples else {"from": "code"}]} for k in stems if k != "room"]
    (out / "song_sources.json").write_text(json.dumps({"song": "song.wav", "parts": parts, "other_way": ""}, indent=1), encoding="utf-8")
    return {"song": str(out / "song.wav"), "seconds": round(len(x) / SR, 3), "peak_db": round(float(20 * np.log10(np.abs(x).max())), 1), "stem_db": {k: round(float(db((v**2).mean())), 1) for k, v in stems.items()}}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="kinearc song", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("build")
    p.add_argument("score")
    p.add_argument("--out_dir", default=".kinearc_analysis/song")
    p.add_argument("--match", help="Follow this reference's band balance and loudness arc (not its notes)")
    p = sub.add_parser("example")
    p.add_argument("out")
    a = ap.parse_args(argv)
    if a.cmd == "example":
        if Path(a.out).exists():
            raise ValueError(f"{a.out} already exists.")
        Path(a.out).write_text(json.dumps(EXAMPLE, indent=1), encoding="utf-8")
        print(f"[song] Wrote {a.out}. Replace the notes with your own.")
    else:
        print(json.dumps(build(a.score, a.out_dir, a.match)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
