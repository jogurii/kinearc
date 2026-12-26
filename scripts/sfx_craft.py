#!/usr/bin/env python3
"""
sfx_craft.py - Build sound effects from recordings, several takes each, and place them without repeats.

    kinearc sfx build sounds.json --out_dir out/sfx [--library <folder>|auto] [--events events.json]
    kinearc sfx check out/sfx/cues.json

sounds.json: {"land": {"kind": "hit", "takes": 4, "layers": [
    {"role": "attack", "find": ["wood tap"]},
    {"role": "body", "find": ["box drop"], "tune": 45},
    {"role": "tail", "file": "my_recording.wav"}]}}
"find" searches the library by name; "file" uses your own recording. Every take cuts a different hit out of the
recordings. Roles set length, filter and level; any layer may override len_ms, hp_hz, lp_hz, gain_db, offset_ms.
"tune" moves a layer with a clear pitch to the nearest octave of a MIDI note.

events.json: [{"sound": "land", "time": 1.5, "main": true, "pan": -0.2}]. The result is a normal cues.json.
bank.json records which recording each take came from. Licences belong to the library: check them there.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

import sfx_suite as suite

SR = suite.SR
ROLES: dict[str, dict[str, float]] = {
    "attack": {"len_ms": 90, "hp_hz": 1200, "gain_db": -3},
    "body": {"len_ms": 450, "hp_hz": 55, "lp_hz": 7000, "gain_db": 0},
    "tail": {"len_ms": 1400, "hp_hz": 250, "lp_hz": 9000, "gain_db": -14},
    "sweep": {"len_ms": 700, "hp_hz": 150, "lp_hz": 9000, "gain_db": 0},
}


def hits_in(x: np.ndarray) -> list[int]:
    """Sample positions where separate hits start, loudest first."""
    h = SR // 200
    n = len(x) // h
    if n < 4:
        return [0]
    e = suite_db(np.sqrt((x[: n * h].reshape(n, h) ** 2).mean(1)))
    out: list[tuple[float, int]] = []
    for i in range(n):
        lo, hi = max(0, i - 4), min(n, i + 3)
        rises = i == 0 or e[i] - e[lo:i].min() > 9
        if rises and e[i] >= e[lo:hi].max() - 6 and e[i] > e.max() - 24:
            if out and i - out[-1][1] < 30:
                continue
            out.append((float(e[i : i + 20].max()), i))
    return [max(0, i * h - SR // 125) for _, i in sorted(out, key=lambda v: -v[0])] or [0]


def suite_db(v: np.ndarray) -> np.ndarray:
    return 20 * np.log10(v + 1e-9)


def pitch_of(x: np.ndarray) -> float | None:
    """MIDI pitch of the strongest partial, or None when the sound has no clear pitch."""
    size = 65536
    p = np.abs(np.fft.rfft(x * np.hanning(len(x)), size)) ** 2
    f = np.fft.rfftfreq(size, 1 / SR)
    p[(f < 90) | (f > 3500)] = 0
    i = int(p.argmax())
    near = np.abs(f - f[i]) < max(12, f[i] * 0.015)
    if p.sum() <= 0 or p[near].sum() / p.sum() < 0.3:
        return None
    return float(69 + 12 * np.log2(f[i] / 440))


def candidates(layer: dict[str, Any], library: Path | None, base: Path) -> list[tuple[str, np.ndarray]]:
    if "file" in layer:
        files = [layer["file"]] if isinstance(layer["file"], str) else layer["file"]
        paths = [(f, Path(f) if Path(f).is_absolute() else base / f) for f in files]
    else:
        find = [layer["find"]] if isinstance(layer["find"], str) else layer["find"]
        if library is None:
            raise ValueError('A layer uses "find" but no --library was given.')
        found = suite.search_library(library, find, max_dur=float(layer.get("max_dur", 20)), limit=int(layer.get("files", 4)))
        if not found:
            raise ValueError(f"No recording matches {find}. Try: kinearc sfx library search <folder> <word>")
        paths = [(h["path"], library / h["path"]) for h in found]
    per_file = []
    for name, p in paths:
        x = suite.read_mono(p)
        if len(x) < 200 or np.abs(x).max() < 1e-4:
            raise ValueError(f"Recording is empty or silent: {name}")
        starts = [0] if layer["role"] == "sweep" else hits_in(x)
        per_file.append([(f"{name}@{s / SR:.2f}s", x[s:]) for s in starts])
    most = max(len(v) for v in per_file)
    return [v[i] for i in range(most) for v in per_file if i < len(v)]


def cut(x: np.ndarray, layer: dict[str, Any], detune: float) -> tuple[np.ndarray, bool]:
    s = {**ROLES[layer["role"]], **layer}
    if layer["role"] == "sweep":
        n = int(SR * s["len_ms"] / 1000)
        peak = int(np.argmax(np.convolve(x * x, np.ones(2048), "same")))
        x = x[max(0, peak - int(n * 0.55)) :]
    x = x[: int(SR * s["len_ms"] / 1000)].copy()
    tuned = False
    if "tune" in s:
        now = pitch_of(x)
        if now is not None:
            shift = (float(s["tune"]) - now + 6) % 12 - 6
            x, tuned = suite._pitch_resample(x, 2 ** (shift / 12)), True
    if not tuned:
        x = suite._pitch_resample(x, detune)
    x = suite._fft_filter(x, s.get("hp_hz"), s.get("lp_hz"))
    if s.get("reverse"):
        x = x[::-1].copy()
    a = min(len(x), int(SR * (0.12 if layer["role"] == "sweep" else 0.002)))
    r = min(len(x), max(int(SR * 0.012), int(len(x) * 0.6)))
    x[:a] *= np.linspace(0, 1, a)
    x[-r:] *= np.linspace(1, 0, r) ** 2
    return x / (np.abs(x).max() + 1e-9) * 10 ** (s["gain_db"] / 20), tuned


def build_sound(name: str, spec: dict[str, Any], out: Path, library: Path | None, base: Path, seed: int) -> dict[str, Any]:
    layers = spec.get("layers") or []
    if not layers:
        raise ValueError(f'"{name}" has no layers.')
    for layer in layers:
        if layer.get("role") not in ROLES or ("find" in layer) == ("file" in layer):
            raise ValueError(f'"{name}": each layer needs a role ({", ".join(ROLES)}) and either "find" or "file".')
    pools = [candidates(layer, library, base) for layer in layers]
    rng = np.random.default_rng(seed)
    files, sources, tuned = [], [], []
    takes = int(spec.get("takes", 4))
    for t in range(takes):
        parts, used = [], []
        for layer, pool in zip(layers, pools):
            src, x = pool[t % len(pool)]
            y, ok = cut(x, layer, 2 ** (rng.uniform(-0.5, 0.5) / 12))
            parts.append((int(SR * float(layer.get("offset_ms", 0)) / 1000), y))
            used.append(src)
            if "tune" in layer:
                tuned.append(ok)
        mix = np.zeros(max(o + len(y) for o, y in parts))
        for o, y in parts:
            mix[o : o + len(y)] += y
        mix = suite.loudness_match(mix)
        path = out / f"{name}_{t + 1}.wav"
        suite.write_wav_mono(path, mix)
        files.append(path.name)
        sources.append(used)
    return {"files": files, "sources": sources, "kind": spec.get("kind", "other"), "different_takes": len({tuple(s) for s in sources}), "tuned": sum(tuned) if tuned else None}


def place(events: list[dict[str, Any]], bank: dict[str, Any], seed: int = 7) -> list[dict[str, Any]]:
    """Give each event the next take of its sound, with a small level difference like a real performance."""
    rng = np.random.default_rng(seed)
    turn: dict[str, int] = {}
    cues = []
    for ev in sorted(events, key=lambda v: float(v["time"])):
        name = ev.get("sound")
        if name not in bank:
            raise ValueError(f'Event at {ev["time"]} s asks for "{name}", which is not in sounds.json.')
        i = turn.get(name, 0)
        turn[name] = i + 1
        files = bank[name]["files"]
        extra = {k: v for k, v in ev.items() if k not in ("sound", "time", "volume")}
        cues.append({"file": files[i % len(files)], "time": float(ev["time"]), "volume": round(float(ev.get("volume", 0.5)) * 10 ** (rng.uniform(-1, 1) / 20), 3), "sound": name, **extra})
    return cues


def check(cues: list[dict[str, Any]], base: Path) -> dict[str, Any]:
    """Faults that can be measured. Whether a sound is good is for the owner's ear."""
    if not cues:
        raise ValueError("The cue list is empty.")
    cues = sorted(cues, key=lambda c: float(c["time"]))
    recorded = set()
    for folder in {(base / c["file"]).parent for c in cues}:
        if (folder / "bank.json").is_file():
            bank = json.loads((folder / "bank.json").read_text(encoding="utf-8"))
            recorded |= {folder / f for b in bank.values() for f in b["files"]}
    issues, last, count = [], {}, {}
    before = None
    for c in cues:
        f, t = str(c["file"]), float(c["time"])
        gap = t - last.get(f, -99.0)
        if gap < 0.3 or (f == before and gap < 1.5):
            count[f] = count.get(f, 0) + 1
        last[f], before = t, f
    for f, n in count.items():
        issues.append({"code": "SAME_TAKE_REPEATED", "file": f, "message": f"The identical file plays twice in a row or within 0.3 s, {n} time(s). Build more takes."})
    for f in last:
        p = Path(f) if Path(f).is_absolute() else base / f
        if not p.is_file():
            issues.append({"code": "MISSING", "file": f, "message": "The file does not exist, so the mix will be silent here."})
            continue
        x = suite.read_mono(p)
        for flag in suite.quality_flags(x)["flags"]:
            issues.append({"code": flag.upper(), "file": f, "message": f"File is {flag.replace('_', ' ')}."})
        if len(x) > 400 and np.abs(x[-40:]).max() > 0.05 * np.abs(x).max():
            issues.append({"code": "CUT_OFF", "file": f, "message": "The end is cut off and may click. Add a fade."})
    for c in cues:
        if c.get("covered"):
            issues.append({"code": "COVERED", "file": str(c["file"]), "message": f"The music covers this effect at {float(c['time']):g} s ({c['clearance_db']:g} dB). Move it, choose a brighter layer or remove it."})
    times = np.array([float(c["time"]) for c in cues])
    busy = max(int(((times >= t) & (times < t + 1)).sum()) for t in times)
    if busy > 12:
        issues.append({"code": "CROWDED", "file": "", "message": f"{busy} effects start within one second. Drop the ones nobody would miss."})
    unknown = sorted(f for f in last if base / f not in recorded)
    return {"passed": not issues, "cues": len(cues), "files": len(last), "balance_measured": all("covered" in c for c in cues), "source_known": len(last) - len(unknown), "source_not_recorded_in_bank": unknown[:20], "issues": issues}


def run_build(args: Any) -> dict[str, Any]:
    spec_path = Path(args.sounds_json)
    spec = json.loads(spec_path.read_text(encoding="utf-8-sig"))
    library = None
    if args.library:
        library = (suite.ai_bridge.get_ai_paths()["repos"].parent / "libraries") if args.library == "auto" else Path(args.library)
        if not library.is_dir():
            raise ValueError(f"Library folder not found: {library}")
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    bank = {name: build_sound(name, s, out, library, spec_path.parent, 100 + i) for i, (name, s) in enumerate(spec.items())}
    (out / "bank.json").write_text(json.dumps(bank, indent=1, ensure_ascii=False), encoding="utf-8")
    page = suite.build_audition_page(out, notes={f: " + ".join(Path(s.split("@")[0]).stem for s in src) for b in bank.values() for f, src in zip(b["files"], b["sources"])}, title="Sound effects")
    res: dict[str, Any] = {"out_dir": str(out), "page": str(page), "sounds": {n: {"takes": len(b["files"]), "different_takes": b["different_takes"], "tuned": b["tuned"]} for n, b in bank.items()}}
    if args.events:
        events = json.loads(Path(args.events).read_text(encoding="utf-8-sig"))
        cues = place(events, bank)
        (out / "cues.json").write_text(json.dumps(cues, indent=1), encoding="utf-8")
        res["cues"] = len(cues)
        res["check"] = check(cues, out)
    return res


def run_check(args: Any) -> dict[str, Any]:
    p = Path(args.cues_json)
    data = json.loads(p.read_text(encoding="utf-8-sig"))
    return check(data["cues"] if isinstance(data, dict) else data, p.parent)
