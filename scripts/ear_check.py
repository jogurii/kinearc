#!/usr/bin/env python3
"""
ear_check.py - Measure a reference song, compare a take with it, copy it for study, and run blind listening tests.

    kinearc ear map song.wav                      hits, 16th grid, level arc, repetition -> sound_map.json
    kinearc ear notes song.wav                    bass and melody line -> notes.json
    kinearc ear compare ref.wav take.wav [--clone]
    kinearc ear copy ref.wav copy.wav             1:1 study copy built from windowed cosines
    kinearc ear abx ref.wav a.wav b.wav --out abx.html
    kinearc ear overlap ref_notes.json my_notes.json

Numbers sort takes. The owner's ear decides.
"""

from __future__ import annotations

import argparse
import base64
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import wave

import numpy as np

SR = 48000
HOP = 240
BANDS = {"sub": (30, 120), "low": (120, 300), "mid": (300, 1000), "highmid": (1000, 3000), "high": (3000, 7000), "air": (7000, 16000)}


def load(path: str | Path, stereo: bool = True) -> np.ndarray:
    """Decode any audio or video file to 48 kHz float, shape (n, 2) or (n,)."""
    if not Path(path).is_file():
        raise FileNotFoundError(f"Audio file not found: {path}")
    proc = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-vn", "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"],
        capture_output=True,
    )
    if proc.returncode != 0 or not proc.stdout:
        raise RuntimeError(f"Could not decode audio from {path}: {proc.stderr.decode(errors='replace').strip()}")
    x = np.frombuffer(proc.stdout, np.float32).reshape(-1, 2).astype(np.float64)
    return x if stereo else x.mean(1)


def save(path: str | Path, x: np.ndarray) -> None:
    if not np.isfinite(x).all():
        raise ValueError(f"{path}: the signal contains NaN or infinity")
    x = x if x.ndim == 2 else np.stack([x, x], 1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).round().astype("<i2").tobytes())


def power(x: np.ndarray, n: int = 1024, hop: int = HOP) -> tuple[np.ndarray, np.ndarray]:
    """Centred power spectrogram: (freqs, power[freq, time])."""
    x = np.pad(x, (n // 2, n))
    count = (len(x) - n) // hop
    win = np.hanning(n + 1)[:-1]
    out = np.empty((n // 2 + 1, count), np.float32)
    for a in range(0, count, 512):
        idx = np.arange(a, min(count, a + 512))[:, None] * hop + np.arange(n)
        out[:, a : a + len(idx)] = (np.abs(np.fft.rfft(x[idx] * win, axis=1)) ** 2).T / win.sum() ** 2
    return np.fft.rfftfreq(n, 1 / SR), out


def band_power(x: np.ndarray, n: int = 1024, hop: int = HOP) -> np.ndarray:
    f, p = power(x, n, hop)
    return np.stack([p[(f >= lo) & (f < hi)].sum(0) for lo, hi in BANDS.values()])


def db(v):
    return 10 * np.log10(np.asarray(v, float) + 1e-12)


def onsets(level: np.ndarray, rise: float = 9.0, gap: int = 12) -> list[int]:
    """Frames where a band jumps by `rise` dB within 10 ms."""
    d = np.zeros_like(level)
    d[2:] = level[2:] - level[:-2]
    floor = level.max() - 32
    out: list[int] = []
    for i in np.argsort(-d):
        if d[i] < rise:
            break
        if level[i : i + 8].max() > floor and all(abs(i - j) >= gap for j in out):
            out.append(int(i))
    return sorted(out)


def estimate_bpm(flux: np.ndarray, lo: float = 70, hi: float = 170) -> float:
    fps = SR / HOP
    z = flux - flux.mean()
    size = 2 ** math.ceil(math.log2(2 * len(z)))
    ac = np.fft.irfft(np.abs(np.fft.rfft(z, size)) ** 2)[: len(z)]
    bpms = np.arange(lo, hi, 0.05)
    score = np.zeros_like(bpms)
    for mult, w in ((1, 1.0), (2, 0.8), (4, 0.6), (8, 0.4)):
        lag = 60 * fps / bpms * mult
        ok = lag < len(ac) - 1
        score[ok] += w * np.interp(lag[ok], np.arange(len(ac)), ac)
    return float(bpms[np.argmax(score * np.exp(-0.5 * (np.log2(bpms / 120) / 0.6) ** 2))])


def sound_map(path: str | Path, bpm: float | None = None) -> dict:
    x = load(path)
    m = x.mean(1)
    p = band_power(m)
    lev = db(p)
    hits = {k: [round(i * HOP / SR, 3) for i in onsets(lev[j])] for j, k in enumerate(BANDS)}
    flux = np.maximum(0, np.diff(lev, axis=1, prepend=lev[:, :1])).sum(0)
    guess = bpm is None
    bpm = bpm or estimate_bpm(flux)
    beat = 60 / bpm
    times = np.array(sorted(t for v in hits.values() for t in v)) if any(hits.values()) else np.zeros(1)
    offset = float(np.angle(np.exp(4j * np.pi * times / beat).mean()) / (4 * np.pi / beat))
    step = beat / 4
    bars = max(1, math.ceil((len(m) / SR - offset) / (4 * beat)))
    grid = {k: ["".join("x" if b * 16 + s in cells else "." for s in range(16)) for b in range(bars)] for k, cells in ((k, {round((t - offset) / step) for t in v}) for k, v in hits.items())}
    secs = int(np.ceil(len(m) / SR))
    arc = [round(float(db((m[s * SR : (s + 1) * SR] ** 2).mean())), 1) for s in range(secs)]
    loud = np.sqrt(np.convolve(m**2, np.ones(960) / 960, "same"))[::HOP]
    width = float(db(((x[:, 0] - x[:, 1]) ** 2).mean() / 4) - db((m**2).mean()))
    n = int(round(4 * beat * SR / HOP))
    full = [flux[int(offset * SR / HOP) + b * n :][:n] for b in range(bars)]
    full = [v for v in full if len(v) == n and v.std() > 0]
    sim = [np.corrcoef(a, b)[0, 1] for i, a in enumerate(full) for b in full[i + 1 :]]
    share = p.sum(1) / p.sum()
    return {
        "file": Path(path).name,
        "duration": round(len(m) / SR, 3),
        "bpm": round(float(bpm), 2),
        "bpm_estimated": guess,
        "beat_offset": round(offset, 3),
        "band_share_pct": {k: round(100 * float(v), 1) for k, v in zip(BANDS, share)},
        "level_arc_db": arc,
        "near_silent_pct": round(100 * float((loud < loud.max() * 10 ** (-32 / 20)).mean()), 1),
        "crest_db": round(float(20 * np.log10(np.abs(m).max() / (np.sqrt((m**2).mean()) + 1e-12) + 1e-12)), 1),
        "side_minus_mid_db": round(width, 1),
        "bar_similarity": round(float(np.mean(sim)), 2) if sim else None,
        "hits": hits,
        "grid_16ths": grid,
    }


def bark(f):
    return 13 * np.arctan(0.00076 * f) + 3.5 * np.arctan((f / 7500) ** 2)


def _spread(size: int, width: float = 1.0) -> np.ndarray:
    d = (np.arange(size)[:, None] - np.arange(size)[None]) * width
    return 10 ** (np.where(d >= 0, -10 * d, 25 * d) / 10)


def audible_error(ref: np.ndarray, take: np.ndarray, n: int) -> tuple[float, float]:
    """Share (%) of time-band cells where the difference rises above an estimated masking threshold, and above it by 3 dB."""
    f, a = power(ref, n, n // 4)
    _, e = power(ref - take, n, n // 4)
    cell = np.minimum(bark(f).astype(int), 24)
    W = np.stack([(cell == i).astype(float) for i in range(25)])
    limit = np.maximum(_spread(25) @ (W @ a) * 10**-1.4, 1e-11)
    over = db(W @ e) - db(limit)
    return 100 * float((over > 0).mean()), 100 * float((over > 3).mean())


def _bandpass(x: np.ndarray, lo: float, hi: float) -> np.ndarray:
    f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(np.fft.rfft(x) * ((f >= lo) & (f < hi)), len(x))


def compare(ref_path: str, take_path: str, clone: bool = False) -> dict:
    R, T = load(ref_path), load(take_path)
    r, t = R.mean(1), T.mean(1)
    pr, pt = band_power(r / (r.std() + 1e-12)), band_power(t / (t.std() + 1e-12))
    k = min(pr.shape[1], pt.shape[1])
    per = SR // HOP
    arc = lambda p: np.array([db(p[:, i * per : (i + 1) * per].sum(0).mean()) for i in range(max(1, k // per))])
    flux = lambda p: np.maximum(0, np.diff(db(p[:, :k]), axis=1))
    ar, at = arc(pr), arc(pt)
    fr, ft = flux(pr), flux(pt)
    corr = lambda a, b: float(np.corrcoef(a, b)[0, 1]) if len(a) > 1 and a.std() > 0 and b.std() > 0 else None
    out = {
        "band_diff_db": {b: round(float(v), 1) for b, v in zip(BANDS, db(pt.mean(1)) - db(pr.mean(1)))},
        "level_arc_diff_db": [round(float(v), 1) for v in at - ar],
        "level_arc_match": None if corr(ar, at) is None else round(corr(ar, at), 2),
        "hit_match": {b: None if corr(fr[i], ft[i]) is None else round(corr(fr[i], ft[i]), 2) for i, b in enumerate(BANDS)},
        "crest_db": [round(float(20 * np.log10(np.abs(v).max() / (v.std() + 1e-12))), 1) for v in (r, t)],
    }
    if clone:
        n = min(len(r), len(t))
        res = {}
        for size in (2048, 512):
            parts = [audible_error(R[:n, c], T[:n, c], size) for c in (0, 1)]
            res[str(size)] = {"above_threshold_pct": round(max(p[0] for p in parts), 1), "above_by_3db_pct": round(max(p[1] for p in parts), 1)}
        out["audible"] = res
        out["residual_db"] = round(float(db(((R[:n] - T[:n]) ** 2).sum()) - db((R[:n] ** 2).sum())), 1)
        out["waveform_match"] = {b: round(corr(_bandpass(r[:n], lo, hi), _bandpass(t[:n], lo, hi)) or 0.0, 3) for b, (lo, hi) in BANDS.items()}
    return out


def dct4(x: np.ndarray) -> np.ndarray:
    """Orthonormal DCT-IV along the last axis (its own inverse)."""
    n = x.shape[-1]
    k = np.arange(n // 2)
    tw = np.exp(-1j * np.pi * (8 * k + 1) / (8 * n))
    z = np.fft.fft((x[..., ::2] + 1j * x[..., ::-1][..., ::2]) * tw, axis=-1) * tw
    out = np.empty(x.shape)
    out[..., ::2] = z.real
    out[..., ::-1][..., ::2] = -z.imag
    return out * math.sqrt(2 / n)


def grains(x: np.ndarray, m: int) -> np.ndarray:
    win = np.sin(np.pi * (np.arange(2 * m) + 0.5) / (2 * m))
    x = np.pad(x, (m, 2 * m))
    count = (len(x) - m) // m
    f = x[np.arange(count)[:, None] * m + np.arange(2 * m)] * win
    h = m // 2
    a, b, c, d = f[:, :h], f[:, h:m], f[:, m : m + h], f[:, m + h :]
    return dct4(np.concatenate([-c[:, ::-1] - d, a - b[:, ::-1]], 1))


def play_grains(c: np.ndarray, m: int, n: int) -> np.ndarray:
    win = np.sin(np.pi * (np.arange(2 * m) + 0.5) / (2 * m))
    u = dct4(c)
    h = m // 2
    p, q = u[:, :h], u[:, h:]
    f = np.concatenate([q, -q[:, ::-1], -p[:, ::-1], -p], 1) * win
    y = np.zeros((len(c) + 1) * m)
    y[: len(c) * m] += f[:, :m].ravel()
    y[m:] += f[:, m:].ravel()
    y = y[m : m + n]
    return np.pad(y, (0, n - len(y)))


def _grain_limit(x: np.ndarray, m: int, detail: float) -> np.ndarray:
    c = grains(x, m)
    f = (np.arange(m) + 0.5) * SR / 2 / m
    cell = np.minimum((bark(f) * 2).astype(int), 49)
    W = np.zeros((50, m))
    W[cell, np.arange(m)] = 1
    t = (c**2) @ W.T @ _spread(50, 0.5).T * 10 ** (-detail / 10)
    if m < 512:
        fade = math.exp(-m / SR / 0.012) * 0.5
        for i in range(1, len(t)):
            t[i] = np.maximum(t[i], t[i - 1] * fade)
    return np.sqrt(np.maximum(t / np.maximum(W.sum(1), 1), 1e-13))[:, cell]


def copy(src: str, out: str, detail: float = 40.0, rounds: int = 8) -> dict:
    """Rebuild a recording from long grains (tones) and short grains (hits), keeping only what is loud enough to matter."""
    x = load(src)
    n = len(x)
    parts, kept, arrays = [], 0, {}
    mid, side = x.mean(1), (x[:, 0] - x[:, 1]) / 2
    for name, v, dt in (("mid", mid, detail), ("side", side, detail - 2)):
        tl, ts = _grain_limit(v, 1024, dt), _grain_limit(v, 96, dt)
        a = b = np.zeros(n)
        for r in range(rounds):
            s = 1 + 7 * (1 - r / max(1, rounds - 1)) ** 2
            L = grains(v - b, 1024)
            L *= np.abs(L) > tl * s
            a = play_grains(L, 1024, n)
            S = grains(v - a, 96)
            S *= np.abs(S) > ts * s * 1.15
            b = play_grains(S, 96, n)
        L = grains(v - b, 1024)
        L *= np.abs(L) > tl
        parts.append(play_grains(L, 1024, n) + b)
        kept += int((L != 0).sum() + (S != 0).sum())
        arrays |= {f"{name}_long": L.astype(np.float32), f"{name}_short": S.astype(np.float32)}
    y = np.stack([parts[0] + parts[1], parts[0] - parts[1]], 1)
    save(out, y)
    np.savez_compressed(Path(out).with_suffix(".npz"), n=n, **arrays)
    return {"out": out, "values_kept_pct_of_samples": round(100 * kept / (2 * n), 1), "residual_db": round(float(db(((x - y) ** 2).sum()) - db((x**2).sum())), 1)}


def _pitch_path(m: np.ndarray, lo: float, hi: float, n: int, tilt: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Best continuous pitch line through a log-frequency spectrogram (Viterbi), one point per 5 ms."""
    f, p = power(m, n)
    s = (f >= lo * 0.9) & (f <= hi * 1.1)
    level = db(p[s])
    g = np.arange(np.log2(lo) * 48, np.log2(hi) * 48) / 48
    q = np.stack([np.interp(g, np.log2(f[s]), level[:, i]) for i in range(level.shape[1])], 1) - tilt * (g - g[0])[:, None]
    size, steps, reach = len(g), q.shape[1], 5
    cost = np.abs(np.arange(-reach, reach + 1)) * 0.5
    score, back, idx = q[:, 0].copy(), np.zeros(q.shape, np.int32), np.arange(size)
    padded = np.full(size + 2 * reach, -1e9)
    for i in range(1, steps):
        padded[reach:-reach] = score
        cand = np.stack([padded[reach - d : reach - d + size] for d in range(-reach, reach + 1)]) - cost[:, None]
        b = cand.argmax(0)
        best = cand[b, idx]
        j = int(score.argmax())
        jump = score[j] - 9
        back[:, i] = np.where(jump > best, j, idx - (b - reach))
        score = np.maximum(jump, best) + q[:, i]
    k = int(score.argmax())
    path = np.zeros(steps, int)
    for i in range(steps - 1, -1, -1):
        path[i] = k
        k = back[k, i]
    lev = q[path, np.arange(steps)]
    return 2 ** g[path], lev, lev - np.percentile(level, 60, axis=0)


def _segments(f: np.ndarray, on: np.ndarray, jump: float) -> list[list[float]]:
    n = 69 + 12 * np.log2(f / 440)
    out, i = [], 0
    while i < len(n):
        if not on[i]:
            i += 1
            continue
        j = i
        while j + 1 < len(n) and on[j + 1] and abs(n[j + 1] - n[j]) < jump:
            j += 1
        if j - i >= 10:
            out.append([round(i * HOP / SR, 3), round((j - i) * HOP / SR, 3), round(float(np.median(n[i + 3 : i + 10])), 1), round(float(n[j - 3]), 1)])
        i = j + 1
    return out


def notes(path: str) -> dict:
    m = load(path, stereo=False)
    m = m / (m.std() + 1e-12)
    bf, bl, _ = _pitch_path(m, 30, 140, 8192, 2)
    mf, ml, mp = _pitch_path(m, 230, 1500, 3072, 0)
    return {
        "bass": _segments(bf, bl > np.percentile(bl, 97) - 16, 1.2),
        "melody": _segments(mf, (mp > 16) & (ml > np.percentile(ml, 97) - 22), 0.7),
    }


def overlap(ref: dict, mine: dict) -> dict:
    out = {}
    for part in ("bass", "melody"):
        a, b = mine.get(part) or [], ref.get(part) or []
        if not a or not b:
            out[part] = {"notes": len(a), "same_time_pct": 0, "same_time_and_pitch_pct": 0, "shared_5_note_shapes": 0}
            continue
        same = lambda tr: sum(any(abs(q[0] - r[0]) < 0.06 and (tr is None or abs(q[2] + tr - r[2]) < 0.6) for r in b) for q in a) / len(a)

        def shapes(v):
            p = [q[2] for q in sorted(v)]
            iv = [round(y - x) for x, y in zip(p, p[1:])]
            return {tuple(iv[i : i + 4]) for i in range(len(iv) - 3)}

        flat = lambda s: len(set(s)) == 1
        out[part] = {
            "notes": len(a),
            "same_time_pct": round(100 * same(None)),
            "same_time_and_pitch_pct": round(100 * max(same(tr) for tr in range(-6, 7))),
            "shared_5_note_shapes": len({s for s in shapes(a) & shapes(b) if not flat(s)}),
        }
    return out


ABX_HTML = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Listening test</title><style>
body{font:17px/1.5 system-ui,sans-serif;margin:0;background:#f4f6f5;color:#17211d}main{max-width:620px;margin:0 auto;padding:32px 20px}h1{font-size:26px;margin:0 0 12px}
button{font:inherit;padding:14px;border:1px solid #17211d;background:#fff;color:inherit;border-radius:6px;cursor:pointer}button:disabled{opacity:.4;cursor:default}button.on{background:#17211d;color:#fff}
.row{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:14px 0}td,th{text-align:left;padding:6px 18px 6px 0}[hidden]{display:none!important}
@media(prefers-color-scheme:dark){body{background:#131a17;color:#e8eeeb}button{background:#1d2723;border-color:#8fa39a}button.on{background:#e8eeeb;color:#131a17}}</style></head><body><main>
<h1>Which one is X?</h1><div id="test"><p>X is exactly the same as A or B. Use earphones and replay as often as you like. In some questions A and B are the same recording, so guess when you hear no difference.</p><p id="count"></p>
<div class="row"><button data-p="A">Play A</button><button data-p="B">Play B</button><button data-p="X">Play X</button></div><div class="row"><button data-a="A" disabled>X is A</button><button data-a="B" disabled>X is B</button></div></div>
<div id="done" hidden><table id="score"></table><p>About half right means guessing. All right, or nearly all, means the difference is audible.</p><div class="row" id="named"></div><button id="again">Start again</button></div></main><script>
const DATA=__DATA__,LEN=__LEN__,EACH=__EACH__,names=Object.keys(DATA),ref=names[0];let C,loaded,buf={},src,at,order,score,map,from;const $=s=>document.getElementById(s),r=n=>Math.floor(Math.random()*n);
function ready(){if(!loaded){C=new AudioContext();loaded=Promise.all(names.map(async k=>{buf[k]=await C.decodeAudioData(Uint8Array.from(atob(DATA[k]),c=>c.charCodeAt(0)).buffer)}))}C.resume();return loaded}
function stop(){if(src){src.onended=null;src.stop();src=null}document.querySelectorAll('.on').forEach(b=>b.classList.remove('on'))}
function next(){stop();from=Math.random();const v=order[at],t=r(2);map={A:t?ref:v,B:t?v:ref,answer:r(2)?'A':'B'};map.X=map[map.answer];$('count').textContent='Question '+(at+1)+' of '+order.length;document.querySelectorAll('[data-a]').forEach(b=>b.disabled=true)}
function start(){at=0;score={};order=[];for(const k of names){score[k]=0;for(let i=0;i<EACH;i++)order.push(k)}for(let i=order.length-1;i;i--){const j=r(i+1);[order[i],order[j]]=[order[j],order[i]]}$('test').hidden=false;$('done').hidden=true;next()}
async function play(b,k,cut){await ready();stop();const g=C.createGain(),q=C.currentTime;src=C.createBufferSource();src.buffer=buf[k];src.connect(g).connect(C.destination);src.onended=stop;if(cut){const L=Math.min(LEN,src.buffer.duration);g.gain.setValueAtTime(0,q);g.gain.linearRampToValueAtTime(1,q+.01);g.gain.setValueAtTime(1,q+L-.02);g.gain.linearRampToValueAtTime(0,q+L);src.start(q,from*(src.buffer.duration-L),L)}else src.start();b.classList.add('on')}
document.querySelectorAll('[data-p]').forEach(b=>b.onclick=async()=>{await play(b,map[b.dataset.p],true);if(b.dataset.p==='X')document.querySelectorAll('[data-a]').forEach(z=>z.disabled=false)});
document.querySelectorAll('[data-a]').forEach(b=>b.onclick=()=>{if(b.dataset.a===map.answer)score[order[at]]++;if(++at<order.length)return next();stop();$('test').hidden=true;$('done').hidden=false;const T=$('score');T.replaceChildren();for(const k of names){const row=T.insertRow();row.insertCell().textContent=k===ref?'Same recording twice (control)':k;row.insertCell().textContent=score[k]+' of '+EACH}});
for(const k of names){const b=document.createElement('button');b.textContent='Play '+k;b.onclick=()=>play(b,k,false);$('named').append(b)}$('again').onclick=start;start()</script></body></html>"""


def abx(ref: str, takes: list[str], out: str, seconds: float = 5.0, each: int = 6) -> dict:
    data = {}
    signals = [load(p) for p in (ref, *takes)]
    n = min(map(len, signals))
    peak = max(np.abs(s[:n]).max() for s in signals)
    gain = min(1.0, 0.96 / (peak + 1e-12))
    with tempfile.TemporaryDirectory() as tmp:
        for i, (path, sig) in enumerate(zip((ref, *takes), signals)):
            name = Path(path).stem
            name = f"{name} {i}" if name in data else name
            wav, flac = Path(tmp) / f"{i}.wav", Path(tmp) / f"{i}.flac"
            save(wav, sig[:n] * gain)
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(wav), str(flac)], check=True)
            data[name] = base64.b64encode(flac.read_bytes()).decode()
    payload = json.dumps(data).replace("<", "\\u003c")
    html = ABX_HTML.replace("__LEN__", str(float(seconds))).replace("__EACH__", str(int(each))).replace("__DATA__", payload)
    Path(out).write_text(html, encoding="utf-8")
    return {"out": out, "questions": each * len(data), "takes": list(data)}


def _write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="kinearc ear", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("map", "notes"):
        p = sub.add_parser(name)
        p.add_argument("audio")
        p.add_argument("--out_dir", default=".kinearc_analysis")
        if name == "map":
            p.add_argument("--bpm", type=float, help="Known tempo; estimated when left out")
    p = sub.add_parser("compare")
    p.add_argument("ref")
    p.add_argument("take")
    p.add_argument("--clone", action="store_true", help="Also measure what is audibly different; needs sample-aligned files")
    p = sub.add_parser("copy")
    p.add_argument("audio")
    p.add_argument("out")
    p.add_argument("--detail", type=float, default=40.0, help="dB below the masking level that is still kept (16 = audible, 40 = close)")
    p = sub.add_parser("abx")
    p.add_argument("ref")
    p.add_argument("takes", nargs="+")
    p.add_argument("--out", default="abx.html")
    p.add_argument("--seconds", type=float, default=5.0)
    p.add_argument("--each", type=int, default=6)
    p = sub.add_parser("overlap")
    p.add_argument("ref_notes")
    p.add_argument("my_notes")
    a = ap.parse_args(argv)

    if a.cmd == "map":
        res = sound_map(a.audio, a.bpm)
        _write(Path(a.out_dir) / "sound_map.json", res)
        print(json.dumps({k: v for k, v in res.items() if k not in ("hits", "grid_16ths")}))
        for b in range(len(res["grid_16ths"]["sub"])):
            print(f"bar {b + 1:2}", " | ".join(f"{k} {res['grid_16ths'][k][b]}" for k in ("sub", "mid", "highmid", "air")))
    elif a.cmd == "notes":
        res = notes(a.audio)
        _write(Path(a.out_dir) / "notes.json", res)
        print(json.dumps({k: {"notes": len(v), "first": v[:8]} for k, v in res.items()}))
    elif a.cmd == "compare":
        print(json.dumps(compare(a.ref, a.take, a.clone), indent=1))
    elif a.cmd == "copy":
        print(json.dumps(copy(a.audio, a.out, a.detail)))
        print("[ear] This file stores the recording itself. Use it to study and to calibrate your ear; do not publish it.")
    elif a.cmd == "abx":
        print(json.dumps(abx(a.ref, a.takes, a.out, a.seconds, a.each)))
    else:
        res = overlap(*(json.loads(Path(p).read_text(encoding="utf-8-sig")) for p in (a.ref_notes, a.my_notes)))
        print(json.dumps(res, indent=1))
        if any(v["same_time_and_pitch_pct"] > 40 or v["shared_5_note_shapes"] for v in res.values()):
            print("[ear] Still close to the reference. Rewrite the notes or the rhythm before publishing.")
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
