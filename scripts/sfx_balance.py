#!/usr/bin/env python3
"""
sfx_balance.py - Set every sound effect against the music that plays under it, then mix.

    kinearc sfx-balance --song song.wav --cues cues.json --out_dir out/mix [--level soft|medium|strong] [--voice vo.wav]

For each cue it finds the band where the effect is clearest and how loud it must be to stand above the song there.
All takes of one sound then share one level, moved at most 3 dB per cue, so a sound never jumps between hits. Cues with
the same "sound" belong together; without it, knock_1.wav and knock_2.wav do. Give the few hits that carry the picture
"main": true: they are set 5 dB above the loudest other effect.
"clearance_db" and "covered" in cues_balanced.json are measured against the song as it is in the finished mix.
Writes cues_balanced.json, effects.wav and mix.wav. By default it carves only the 280-3500 Hz mid band of the song
while effects sound (leaving <280 Hz bass and kick untouched at 0 dB ducking); pass --fullband for whole-mix ducking.
With --voice the levels follow the speech: 7 to 18 dB under it, by --level and "main". Use cues_balanced.json with `kinearc audio mix`
for the final narrated mix; mix.wav is a preview there. --room puts all effects in one small shared room.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import sys

import numpy as np

from ear_check import SR, db, load, save
from song_forge import limit

# target dB above the song (normal, main), saturation, effects gain, song trim dB, song dip dB
LEVELS = {"soft": (8, 13, 0.0, 0.8, 0.0, -1.5), "medium": (16, 21, 1.4, 0.69, -1.0, -3.5), "strong": (16, 21, 2.2, 0.8, -1.5, -3.5)}
UNDER_VOICE = {"soft": (18, 14), "medium": (14, 10), "strong": (11, 7)}  # dB below speech: normal, main
STEADY = 3.0  # one sound moves at most this many dB around its usual level
MAIN_LEAD = 5.0
CEILING = -4.5
CLEAR = {False: 0.0, True: 6.0}  # dB above the song in the clearest band: normal, main
SIZE = 4096
EDGES = np.geomspace(100, 14000, 20)
_WIN = np.hanning(SIZE)
_F = np.fft.rfftfreq(SIZE, 1 / SR)
_FLOOR = (_WIN.sum() * 10 ** (-66 / 20) / 2) ** 2


def _bands(y: np.ndarray) -> np.ndarray:
    p = np.abs(np.fft.rfft(np.pad(y, (0, max(0, SIZE - len(y))))[:SIZE] * _WIN)) ** 2
    return np.array([p[(_F >= a) & (_F < b)].sum() for a, b in zip(EDGES, EDGES[1:])])


def clearance(song: np.ndarray, at: float, x: np.ndarray) -> float:
    """dB by which the effect rises above the song in its clearest band, at its loudest moment."""
    y = x.mean(1)
    centre = int(np.argmax(np.convolve(y * y, np.ones(1024), "same")))
    a = max(0, centre - 600)
    j = int(np.clip(int(at * SR) + a, 0, max(0, len(song) - SIZE)))
    under = _bands(song[j : j + SIZE].mean(1))
    leak = np.maximum(np.r_[0, under[:-1]] * 0.06, np.r_[under[1:], 0] * 0.01)
    return float(db((_bands(y[a : a + SIZE]) / (np.maximum(under, leak) + _FLOOR)).max()))


def loud_50ms(y: np.ndarray) -> np.ndarray:
    return db(np.convolve(y * y, np.ones(2400) / 2400, "same"))


def steady_levels(cues: list[dict], needed: list[float]) -> list[float]:
    """One level per sound with small moves around it, and main hits above every other effect."""
    groups: dict[str, list[int]] = {}
    for i, c in enumerate(cues):
        name = c.get("sound") or re.sub(r"[_-]?\d+$", "", Path(c["file"]).stem)
        groups.setdefault(f"{name}|{bool(c.get('main'))}", []).append(i)
    levels = [0.0] * len(cues)
    for idx in groups.values():
        usual = float(np.median([needed[i] for i in idx]))
        top = CEILING - (0 if cues[idx[0]].get("main") else MAIN_LEAD)
        for i in idx:
            move = float(np.clip(0.3 * (needed[i] - usual), -STEADY, STEADY))
            levels[i] = float(np.clip(min(usual, top) + move, -46, top))
    others = [v for v, c in zip(levels, cues) if not c.get("main")]
    return [max(v, max(others) + MAIN_LEAD) if c.get("main") and others else v for v, c in zip(levels, cues)]


def _split_3band(x: np.ndarray, sr: int = SR, low_hz: float = 280.0, high_hz: float = 3500.0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Zero-phase 3-band split with smooth raised-cosine crossovers (low + mid + high == x)."""
    n = len(x)
    freqs = np.fft.rfftfreq(n, 1.0 / sr)
    spec = np.fft.rfft(x, axis=0)

    def _lp_mask(fc: float) -> np.ndarray:
        lo, hi = fc * 0.8, fc * 1.2
        t = np.clip((freqs - lo) / max(hi - lo, 1e-6), 0.0, 1.0)
        return (0.5 * (1.0 + np.cos(np.pi * t)))[:, None]

    w_low = _lp_mask(low_hz)
    w_high = 1.0 - _lp_mask(high_hz)
    w_mid = np.clip(1.0 - w_low - w_high, 0.0, 1.0)
    low = np.fft.irfft(spec * w_low, n=n, axis=0)
    mid = np.fft.irfft(spec * w_mid, n=n, axis=0)
    high = np.fft.irfft(spec * w_high, n=n, axis=0)
    return low, mid, high


def balance(song: np.ndarray, cues: list[dict], base: Path, level: str, voice: np.ndarray | None = None, room: float = 0.0, carve: bool = True) -> tuple[list[dict], np.ndarray, np.ndarray]:
    normal, main_, drive, gain, trim, dip = LEVELS[level]
    n = len(song)
    bus = np.zeros((n, 2))
    placed, cache = [], {}
    bus_loss = min(0.0, float(20 * np.log10(gain * (drive / np.tanh(drive) if drive else 1.0))))
    speech = loud_50ms(voice.mean(1)) if voice is not None else None
    usual = float(np.percentile(speech[speech > speech.max() - 30], 90)) if speech is not None else 0.0
    for c in cues:
        name, at = c["file"], float(c["time"])
        if not 0 <= at < n / SR:
            raise ValueError(f"Cue {name} at {at} s lies outside the song ({n / SR:.2f} s).")
        if name not in cache:
            p = Path(name)
            x = load(p if p.is_absolute() else base / p)
            peak = np.abs(x).max()
            if peak < 1e-5:
                raise ValueError(f"Cue file is silent: {name}")
            cache[name] = x / peak, peak
        x, peak = cache[name]
        want = main_ if c.get("main") else normal
        vol = want - clearance(song, at, x) - bus_loss
        if speech is not None:
            i = int(at * SR)
            now = float(speech[i : i + max(len(x), 2400)].max())
            spoken = now > usual - 20
            ref = float(np.clip(now, usual - 6, usual)) if spoken else usual
            loudest = float(loud_50ms(np.pad(x.mean(1), (0, 2400))).max())
            vol = min(ref - UNDER_VOICE[level][bool(c.get("main"))] - loudest, CEILING)
            c = {**c, "under_voice": spoken}
        placed.append((c, at, x, peak, vol))
    levels = [p[4] for p in placed] if speech is not None else steady_levels(cues, [p[4] for p in placed])
    for (c, at, x, _, _), vol in zip(placed, levels):
        a = (float(c.get("pan", 0)) + 1) * np.pi / 4
        i = int(round(at * SR))
        k = min(len(x), n - i)
        bus[i : i + k] += x[:k] * 10 ** (vol / 20) * np.sqrt(2) * np.array([np.cos(a), np.sin(a)])

    def saturate(y: np.ndarray) -> np.ndarray:
        return (np.tanh(y * drive) / np.tanh(drive) if drive else y) * gain

    bus = saturate(bus)
    if room:
        from audio_mix import MIX_SAMPLE_RATE, _convolve_room_bus

        assert MIX_SAMPLE_RATE == SR
        bus = bus + room * np.asarray(_convolve_room_bus(bus), float).reshape(-1, 2)[:n]
    env = np.sqrt(np.maximum(np.convolve((bus**2).mean(1), np.ones(480) / 480, "same"), 0))
    act = np.clip((20 * np.log10(env + 1e-6) + 34) / 18, 0, 1)
    act = np.lib.stride_tricks.sliding_window_view(np.pad(act, 1200, "edge"), 2401).max(1)
    act = np.convolve(np.pad(act, 1200, "edge"), np.ones(2401) / 2401, "valid")
    if carve:
        low, mid, high = _split_3band(song)
        g_low = 10 ** (trim / 20)
        g_mid = 10 ** ((trim + dip * act) / 20)[:, None]
        g_high = 10 ** ((trim + 0.3 * dip * act) / 20)[:, None]
        under = low * g_low + mid * g_mid + high * g_high
    else:
        under = song * 10 ** ((trim + dip * act) / 20)[:, None]
    out = []
    for (c, at, x, peak, _), vol in zip(placed, levels):
        clear = clearance(under, at, saturate(x * 10 ** (vol / 20)))
        name = c["file"]
        file = Path(os.path.abspath(name if Path(name).is_absolute() else base / name)).as_posix()
        limit_db = CLEAR[bool(c.get("main")) and speech is None]
        out.append({**c, "file": file, "volume": round(10 ** (vol / 20) / peak, 4), "clearance_db": round(clear, 1), "covered": bool(clear < limit_db)})
    return out, bus, under


def loudness(path: Path) -> float | None:
    import re
    import subprocess

    err = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", str(path), "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    found = re.findall(r"I:\s+(-?[\d.]+) LUFS", err)
    return float(found[-1]) if found else None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="kinearc sfx-balance", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--song", required=True)
    ap.add_argument("--cues", required=True)
    ap.add_argument("--out_dir", default=".kinearc_analysis/mix")
    ap.add_argument("--level", choices=LEVELS, default="medium")
    ap.add_argument("--song_vol", type=float, default=1.0, help="Music volume of the final mix, the same as bgm_vol")
    ap.add_argument("--voice", help="Narration that effects must stay under")
    ap.add_argument("--room", type=float, default=0.12, help="Shared room for all effects, 0 turns it off")
    ap.add_argument("--fullband", action="store_true", help="Duck the whole song instead of 3-band frequency carving")
    a = ap.parse_args(argv)
    path = Path(a.cues)
    cues = json.loads(path.read_text(encoding="utf-8-sig"))
    cues = cues["cues"] if isinstance(cues, dict) else cues
    if not cues:
        raise ValueError("The cue list is empty.")
    song = load(a.song) * a.song_vol
    voice = None
    if a.voice:
        voice = load(a.voice)[: len(song)]
        voice = np.pad(voice, ((0, len(song) - len(voice)), (0, 0)))
    done, fx, under = balance(song, cues, path.parent, a.level, voice, a.room, carve=not a.fullband)
    mix = limit(under + fx if voice is None else under + fx + voice, 10 ** (-2.6 / 20))
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "cues_balanced.json").write_text(json.dumps(done, indent=1), encoding="utf-8")
    save(out / "effects.wav", limit(fx, 0.95))
    save(out / "mix.wav", mix)
    quiet = [f"{c['file']}@{c['time']}" for c in done if c["covered"]]
    per = [round(float(db((under[s * SR : (s + 1) * SR] ** 2).mean()) - db((fx[s * SR : (s + 1) * SR] ** 2).mean() + 1e-9))) for s in range(len(song) // SR)]
    print(json.dumps({"level": a.level, "carve_mode": "fullband" if a.fullband else "3-band", "cues": len(done), "effects_lufs": loudness(out / "effects.wav"), "mix_lufs": loudness(out / "mix.wav"), "peak_db": round(float(20 * np.log10(np.abs(mix).max())), 1), "song_minus_effects_db_per_second": per, "still_covered": quiet}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
