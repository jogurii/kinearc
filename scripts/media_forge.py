#!/usr/bin/env python3
"""
media_forge.py — Zero-External-Platform 2D Sticker Cutouts, Procedural VFX Textures,
Layered SFX Recipes, Seamless BGM Loops & Audition Pages for kinearc.

Uses only core kinearc dependencies (`opencv-python`, `numpy`, `ffmpeg`).
"""

from __future__ import annotations

import argparse
import html
import json
import math
import subprocess
import sys
import wave
from pathlib import Path
from typing import Any

import cv2
import numpy as np

SAMPLE_RATE = 48000


def _parse_hex_bgr(hex_color: str) -> tuple[int, int, int]:
    s = hex_color.strip().lstrip("#")
    if len(s) != 6:
        raise ValueError(f"Expected 6-digit hex color, got {hex_color!r}")
    r, g, b = int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)
    return (b, g, r)


def make_sticker_cutout(
    in_path: str | Path,
    out_path: str | Path,
    *,
    size: int = 512,
    tolerance: float = 24.0,
    outline_px: int = 10,
    outline_color: str = "#ffffff",
    shadow: bool = True,
    padding: float = 0.08,
    despill: bool = True,
    erode_px: int = 1,
) -> dict[str, Any]:
    """Remove solid background via CIE Lab border flood-fill, decontaminate edge fringe, and export crisp transparent/outlined PNG."""
    src = cv2.imread(str(in_path), cv2.IMREAD_UNCHANGED)
    if src is None:
        raise FileNotFoundError(f"Could not read image: {in_path}")

    bg_bgr_med: np.ndarray | None = None
    if src.ndim == 2:
        src = cv2.cvtColor(src, cv2.COLOR_GRAY2BGRA)
    elif src.shape[2] == 3:
        bgr = src
        h, w = bgr.shape[:2]
        lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
        strip = max(2, min(h, w) // 40)
        border = np.concatenate(
            [
                lab[:strip, :, :].reshape(-1, 3),
                lab[h - strip :, :, :].reshape(-1, 3),
                lab[:, :strip, :].reshape(-1, 3),
                lab[:, w - strip :, :].reshape(-1, 3),
            ],
            axis=0,
        )
        border_bgr = np.concatenate(
            [
                bgr[:strip, :, :].reshape(-1, 3),
                bgr[h - strip :, :, :].reshape(-1, 3),
                bgr[:, :strip, :].reshape(-1, 3),
                bgr[:, w - strip :, :].reshape(-1, 3),
            ],
            axis=0,
        )
        bg_lab = np.median(border, axis=0)
        bg_bgr_med = np.median(border_bgr, axis=0).astype(np.float32)
        dist = np.linalg.norm(lab - bg_lab[None, None, :], axis=2)
        bg_cand = (dist <= float(tolerance)).astype(np.uint8)

        # Keep only border-connected background regions so interior colors stay intact.
        mask = np.zeros((h + 2, w + 2), dtype=np.uint8)
        work = bg_cand.copy()
        for x in range(w):
            if work[0, x] == 1:
                cv2.floodFill(work, mask, (x, 0), 2)
            if work[h - 1, x] == 1:
                cv2.floodFill(work, mask, (x, h - 1), 2)
        for y in range(h):
            if work[y, 0] == 1:
                cv2.floodFill(work, mask, (0, y), 2)
            if work[y, w - 1] == 1:
                cv2.floodFill(work, mask, (w - 1, y), 2)
        alpha = np.where(work == 2, 0, 255).astype(np.uint8)
        if erode_px > 0:
            ek = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (erode_px * 2 + 1, erode_px * 2 + 1))
            alpha = cv2.erode(alpha, ek, iterations=1)
        alpha = cv2.GaussianBlur(alpha, (3, 3), 0.7)
        bgr_clean = bgr.astype(np.float32)
        if despill and bg_bgr_med is not None:
            # Remove background color bleed from semi-transparent edge pixels
            edge = (alpha > 4) & (alpha < 250)
            if np.any(edge):
                a_f = np.clip(alpha[edge].astype(np.float32) / 255.0, 0.15, 1.0)[:, None]
                bgr_clean[edge] = np.clip((bgr_clean[edge] - (1.0 - a_f) * bg_bgr_med[None, :]) / a_f, 0.0, 255.0)
        bgra = np.dstack([bgr_clean.astype(np.uint8), alpha])
    else:
        bgra = src.copy()

    # Auto-crop to opaque bounding box
    ys, xs = np.where(bgra[:, :, 3] > 16)
    if ys.size > 0 and xs.size > 0:
        bgra = bgra[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]

    # Fit inside target square with padding
    pad_px = int(round(size * max(0.02, min(0.3, padding)))) + max(0, outline_px) + (16 if shadow else 0)
    avail = max(32, size - pad_px * 2)
    ch, cw = bgra.shape[:2]
    scale = min(avail / max(1, cw), avail / max(1, ch))
    nw, nh = max(1, int(round(cw * scale))), max(1, int(round(ch * scale)))
    interp = cv2.INTER_AREA if scale < 1.0 else cv2.INTER_CUBIC
    resized = cv2.resize(bgra, (nw, nh), interpolation=interp)

    canvas = np.zeros((size, size, 4), dtype=np.uint8)
    ox = (size - nw) // 2
    oy = (size - nh) // 2
    canvas[oy : oy + nh, ox : ox + nw] = resized

    alpha_mask = canvas[:, :, 3]
    out_canvas = np.zeros((size, size, 4), dtype=np.float32)

    def _alpha_over(dst: np.ndarray, src_rgba: np.ndarray) -> np.ndarray:
        sa = src_rgba[:, :, 3:4] / 255.0
        da = dst[:, :, 3:4] / 255.0
        oa = sa + da * (1.0 - sa)
        safe_oa = np.maximum(oa, 1e-6)
        rgb = (src_rgba[:, :, :3] * sa + dst[:, :, :3] * da * (1.0 - sa)) / safe_oa
        return np.concatenate([rgb, oa * 255.0], axis=2)

    if outline_px > 0:
        k = outline_px * 2 + 1
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
        dilated = cv2.dilate(alpha_mask, kernel)
        dilated = cv2.GaussianBlur(dilated, (3, 3), 0.8)
    else:
        dilated = alpha_mask

    if shadow:
        sh_alpha = np.roll(dilated, shift=(10, 6), axis=(0, 1))
        sh_alpha = cv2.GaussianBlur(sh_alpha, (21, 21), 7.0).astype(np.float32) * 0.42
        sh_layer = np.zeros((size, size, 4), dtype=np.float32)
        sh_layer[:, :, 3] = sh_alpha
        out_canvas = _alpha_over(out_canvas, sh_layer)

    if outline_px > 0:
        ob, og, or_ = _parse_hex_bgr(outline_color)
        ol_layer = np.zeros((size, size, 4), dtype=np.float32)
        ol_layer[:, :, 0] = ob
        ol_layer[:, :, 1] = og
        ol_layer[:, :, 2] = or_
        ol_layer[:, :, 3] = dilated.astype(np.float32)
        out_canvas = _alpha_over(out_canvas, ol_layer)

    out_canvas = _alpha_over(out_canvas, canvas.astype(np.float32))
    out_u8 = np.clip(np.round(out_canvas), 0, 255).astype(np.uint8)
    out_file = Path(out_path).resolve()
    out_file.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out_file), out_u8)
    return {"ok": True, "out": str(out_file), "size": size}


def generate_vfx_texture(preset: str, out_path: str | Path, *, size: int = 512, seed: int = 42) -> dict[str, Any]:
    """Generate a clean white+alpha procedural VFX overlay texture for Canvas/WebGL2 scenes."""
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    nx = (x - (size - 1) * 0.5) / (size * 0.5)
    ny = (y - (size - 1) * 0.5) / (size * 0.5)
    r = np.sqrt(nx * nx + ny * ny)
    theta = np.arctan2(ny, nx)
    rng = np.random.default_rng(seed)

    if preset == "shockwave_ring":
        alpha = np.exp(-((r - 0.72) ** 2) / (2 * 0.055 ** 2)) * (0.85 + 0.15 * np.sin(theta * 14.0))
    elif preset == "star_flare":
        rays = np.power(np.abs(np.cos(theta * 2.0)), 14.0) * np.exp(-r * 2.6)
        core = np.exp(-(r ** 2) / (2 * 0.14 ** 2))
        alpha = np.clip(core + rays * 0.9, 0.0, 1.0)
    elif preset == "radial_glow":
        alpha = np.exp(-(r ** 2) / (2 * 0.34 ** 2)) * np.clip(1.0 - r, 0.0, 1.0)
    elif preset == "wind_ribbon":
        wave_y = 0.22 * np.sin(nx * math.pi * 1.4)
        band = np.exp(-((ny - wave_y) ** 2) / (2 * 0.07 ** 2))
        taper = np.clip(1.0 - np.abs(nx) ** 1.6, 0.0, 1.0)
        alpha = band * taper
    elif preset == "spark_burst":
        alpha = np.zeros((size, size), dtype=np.float32)
        for _ in range(28):
            ang = float(rng.uniform(0, math.tau))
            rad = float(rng.uniform(0.18, 0.88))
            cx = int((math.cos(ang) * rad * 0.5 + 0.5) * (size - 1))
            cy = int((math.sin(ang) * rad * 0.5 + 0.5) * (size - 1))
            tx = int((math.cos(ang) * max(0.05, rad - 0.14) * 0.5 + 0.5) * (size - 1))
            ty = int((math.sin(ang) * max(0.05, rad - 0.14) * 0.5 + 0.5) * (size - 1))
            cv2.line(alpha, (tx, ty), (cx, cy), 1.0, thickness=max(2, size // 120), lineType=cv2.LINE_AA)
        alpha = cv2.GaussianBlur(alpha, (0, 0), 1.8)
    else:
        raise ValueError(f"Unknown VFX texture preset {preset!r}")

    a = np.clip(alpha, 0.0, 1.0)
    rgba = np.zeros((size, size, 4), dtype=np.uint8)
    rgba[:, :, :3] = 255
    rgba[:, :, 3] = np.clip(np.round(a * 255.0), 0, 255).astype(np.uint8)
    out_file = Path(out_path).resolve()
    out_file.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out_file), rgba)
    return {"ok": True, "preset": preset, "out": str(out_file), "size": size}


def _decode_stereo_48k(path: Path) -> np.ndarray:
    proc = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-acodec", "pcm_f32le", "-ac", "2", "-ar", str(SAMPLE_RATE), "pipe:1"],
        capture_output=True,
        check=True,
    )
    arr = np.frombuffer(proc.stdout, dtype="<f4")
    return arr.reshape(-1, 2) if arr.size else np.zeros((0, 2), dtype=np.float32)


def _write_wav_48k(path: Path, stereo: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(stereo, -1.0, 1.0)
    pcm = (clipped * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())


def _seam_jump(loop: np.ndarray) -> float:
    """Measure sample step discontinuity across the loop wrap boundary (< 3.0 is virtually invisible)."""
    m = loop.mean(axis=1).astype(np.float64)
    if m.size < 4:
        return 0.0
    typical = float(np.median(np.abs(np.diff(m)))) + 1e-9
    return float(abs(m[0] - m[-1]) / typical)


def _stft_log_bands_numpy(mono: np.ndarray, *, hop: int = 512, n_fft: int = 2048, bands: int = 40) -> tuple[np.ndarray, np.ndarray, int]:
    """Pure-NumPy log-frequency spectral band features + onset curve (zero scipy dependency)."""
    x = mono.astype(np.float64)
    if x.size < n_fft:
        return np.zeros((1, bands), dtype=np.float64), np.zeros((1,), dtype=np.float64), hop
    n_frames = 1 + (x.size - n_fft) // hop
    strides = (x.strides[0] * hop, x.strides[0])
    frames = np.lib.stride_tricks.as_strided(x, shape=(n_frames, n_fft), strides=strides)
    win = np.hanning(n_fft)[None, :]
    spec = np.abs(np.fft.rfft(frames * win, axis=1))
    freqs = np.fft.rfftfreq(n_fft, 1.0 / SAMPLE_RATE)
    edges = np.geomspace(60.0, 12000.0, bands + 1)
    fb = np.zeros((n_frames, bands), dtype=np.float64)
    for b in range(bands):
        mask = (freqs >= edges[b]) & (freqs < edges[b + 1])
        if np.any(mask):
            fb[:, b] = spec[:, mask].sum(axis=1)
    feat = np.log1p(fb * 100.0)
    onset = np.maximum(0.0, np.diff(feat, axis=0, prepend=feat[:1])).sum(axis=1)
    feat = feat / (np.linalg.norm(feat, axis=1, keepdims=True) + 1e-9)
    onset = onset / (float(onset.max()) + 1e-9)
    return feat, onset, hop


def find_music_loop(
    stereo: np.ndarray,
    bpm: float,
    bars: int,
    *,
    start_hint: float = 0.0,
    beats_per_bar: int = 4,
    tempo_tol: float = 0.05,
) -> dict[str, float]:
    """
    Search for the cleanest musical bar-boundary loop near `bars` at `bpm`.
    Handles slight AI-music tempo drift (e.g. ACE-Step 108 -> 107.2 BPM) by scoring
    bar-level spectral self-similarity across the wrap seam + downbeat onset strength.
    """
    feat, onset, hop = _stft_log_bands_numpy(stereo.mean(axis=1))
    fps = SAMPLE_RATE / float(hop)
    bar_f = max(4, int(round(beats_per_bar * 60.0 / float(bpm) * fps)))
    l0 = max(bar_f, int(bars) * bar_f)
    ls = range(max(bar_f, int(l0 * (1.0 - tempo_tol))), int(l0 * (1.0 + tempo_tol)) + 1)
    s_lo = max(0, int((start_hint - 60.0 / float(bpm) * beats_per_bar) * fps))
    s_hi = int((start_hint + 2.0 * 60.0 / float(bpm) * beats_per_bar) * fps)

    best: tuple[float, int, int] = (-1e9, s_lo, l0)
    kernel = np.ones(bar_f, dtype=np.float64) / float(bar_f)
    for cand_l in ls:
        n = feat.shape[0] - cand_l - bar_f
        if n <= s_lo:
            continue
        sim = np.einsum("ij,ij->i", feat[: n + bar_f], feat[cand_l : cand_l + n + bar_f])
        win = np.convolve(sim, kernel, mode="valid")
        hi = min(s_hi, win.size - 1)
        if hi <= s_lo:
            continue
        cand = win[s_lo:hi] + 0.15 * onset[s_lo:hi]
        idx = int(cand.argmax())
        if float(cand[idx]) > best[0]:
            best = (float(cand[idx]), s_lo + idx, cand_l)

    score, s_best, l_best = best
    len_s = l_best / fps
    eff_bpm = round(bars * beats_per_bar * 60.0 / max(1e-6, len_s), 2)
    return {
        "start_s": round(s_best / fps, 4),
        "length_s": round(len_s, 4),
        "score": round(score, 3),
        "effective_bpm": eff_bpm,
    }


def make_seamless_loop(
    source_path: str | Path,
    out_path: str | Path,
    *,
    length_sec: float = 16.0,
    xfade_sec: float | None = None,
    start_sec: float = 0.0,
    bpm: float | None = None,
    bars: int | None = None,
    beats_per_bar: int = 4,
    search: bool = True,
    preview: bool = False,
) -> dict[str, Any]:
    """Create a seamless equal-power crossfaded stereo WAV loop (with auto-BPM bar search for music)."""
    src = _decode_stereo_48k(Path(source_path).resolve())
    if len(src) < SAMPLE_RATE:
        raise ValueError("Source audio is too short to loop.")

    target_len = float(length_sec)
    cur_start = float(start_sec)
    found: dict[str, float] | None = None
    if bpm and bars:
        target_len = (60.0 / float(bpm)) * float(beats_per_bar) * float(bars)
        if xfade_sec is None:
            xfade_sec = 0.04
        if search and len(src) > int((target_len + 2.5) * SAMPLE_RATE):
            found = find_music_loop(src, float(bpm), int(bars), start_hint=cur_start, beats_per_bar=beats_per_bar)
            cur_start = float(found["start_s"])
            target_len = float(found["length_s"])
    if xfade_sec is None:
        xfade_sec = 1.5
    xf = min(float(xfade_sec), target_len * 0.25)

    start_i = max(0, int(round(cur_start * SAMPLE_RATE)))
    n_len = int(round(target_len * SAMPLE_RATE))
    n_xf = max(64, int(round(xf * SAMPLE_RATE)))
    need = n_len + n_xf
    if start_i + need > len(src):
        start_i = max(0, len(src) - need)
    seg = src[start_i : start_i + need]
    if len(seg) < need:
        reps = int(math.ceil(need / max(1, len(seg))))
        seg = np.tile(seg, (reps, 1))[:need]

    body = seg[:n_len].copy()
    tail = seg[n_len : n_len + n_xf]
    t = np.linspace(0.0, math.pi * 0.5, n_xf, dtype=np.float32)[:, None]
    fade_in = np.sin(t)
    fade_out = np.cos(t)
    body[:n_xf] = body[:n_xf] * fade_in + tail * fade_out

    peak = float(np.max(np.abs(body))) if body.size else 1.0
    if peak > 0.95:
        body *= 0.92 / peak

    out = Path(out_path).resolve()
    _write_wav_48k(out, body)
    result: dict[str, Any] = {
        "ok": True,
        "out": str(out),
        "length_sec": round(n_len / SAMPLE_RATE, 3),
        "xfade_sec": round(n_xf / SAMPLE_RATE, 3),
        "seam_jump": round(_seam_jump(body), 2),
    }
    if found:
        result.update(
            {
                "start_sec": round(found["start_s"], 3),
                "effective_bpm": found["effective_bpm"],
                "seam_match": found["score"],
            }
        )
    if preview:
        pv = out.with_name(out.stem + "_preview.wav")
        _write_wav_48k(pv, np.concatenate([body, body], axis=0))
        result["preview"] = str(pv)
    return result


def build_audition_page(folder: str | Path) -> dict[str, Any]:
    """Write a standalone interactive HTML listening board with Keep/Maybe/No verdicts and JSON copy."""
    root = Path(folder).resolve()
    files = sorted(p for p in root.iterdir() if p.is_file() and p.suffix.lower() in {".wav", ".mp3", ".ogg", ".m4a"})
    rows = []
    for f in files:
        name = html.escape(f.name)
        rows.append(
            f'<div class="card" data-file="{name}"><div class="name">{name}</div>'
            f'<audio controls preload="metadata" src="{name}"></audio>'
            f'<div class="btns">'
            f'<button class="pick keep" onclick="setV(this,\'keep\')">Keep</button>'
            f'<button class="pick maybe" onclick="setV(this,\'maybe\')">Maybe</button>'
            f'<button class="pick no" onclick="setV(this,\'no\')">No</button>'
            f'</div><input class="note" placeholder="Optional note..." oninput="syncJson()" /></div>'
        )
    doc = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>kinearc Audio Audition</title>
<style>
body{{font-family:system-ui,-apple-system,sans-serif;background:#0b0d12;color:#e8ecf4;margin:28px;}}
.top{{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:16px;flex-wrap:wrap;}}
h1{{font-size:20px;margin:0;}}
.copy{{background:#2563eb;color:#fff;border:0;border-radius:8px;padding:9px 14px;font-weight:700;cursor:pointer;}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:12px;}}
.card{{background:#141824;border:1px solid #242b3d;border-radius:10px;padding:12px;display:flex;flex-direction:column;gap:8px;}}
.name{{font-size:13px;font-weight:700;word-break:break-all;}}
audio{{width:100%;height:34px;}}
.btns{{display:flex;gap:6px;}}
.pick{{flex:1;background:#1e2436;color:#cbd5e1;border:1px solid #334155;border-radius:6px;padding:5px;cursor:pointer;font-weight:600;}}
.pick.active.keep{{background:#15803d;border-color:#22c55e;color:#fff;}}
.pick.active.maybe{{background:#a16207;border-color:#facc15;color:#fff;}}
.pick.active.no{{background:#991b1b;border-color:#f87171;color:#fff;}}
.note{{background:#0f1320;color:#e2e8f0;border:1px solid #263046;border-radius:6px;padding:6px 8px;font-size:12px;}}
</style></head><body>
<div class="top"><h1>kinearc Audio Audition ({len(files)} clips)</h1>
<button class="copy" onclick="copyPicks()">Copy Picks JSON</button></div>
<div class="grid">{"".join(rows)}</div>
<script>
const state = {{}};
function setV(btn, v) {{
  const card = btn.closest('.card');
  const f = card.dataset.file;
  card.querySelectorAll('.pick').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  state[f] = Object.assign(state[f] || {{}}, {{ v }});
}}
function syncJson() {{
  document.querySelectorAll('.card').forEach(c => {{
    const f = c.dataset.file;
    const n = c.querySelector('.note').value.trim();
    if (n) state[f] = Object.assign(state[f] || {{}}, {{ note: n }});
    else if (state[f]) delete state[f].note;
  }});
}}
function copyPicks() {{
  syncJson();
  const txt = JSON.stringify(state, null, 2);
  navigator.clipboard?.writeText(txt);
  alert('Copied picks JSON:\\n' + txt);
}}
</script>
</body></html>"""
    out = root / "index.html"
    out.write_text(doc, encoding="utf-8")
    return {"ok": True, "out": str(out), "clips": len(files)}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="media_forge.py", description="kinearc 2D cutout, VFX texture, and audio loop/audition utilities.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_cut = sub.add_parser("cutout", help="Remove background and export outlined sticker PNG.")
    p_cut.add_argument("input", help="Source image path")
    p_cut.add_argument("output", help="Output transparent PNG path")
    p_cut.add_argument("--size", type=int, default=512)
    p_cut.add_argument("--tolerance", type=float, default=24.0)
    p_cut.add_argument("--outline", type=int, default=10)
    p_cut.add_argument("--outline-color", default="#ffffff")
    p_cut.add_argument("--no-shadow", action="store_true")
    p_cut.add_argument("--no-despill", action="store_true")
    p_cut.add_argument("--erode", type=int, default=1)

    p_vfx = sub.add_parser("vfx-tex", help="Generate procedural white+alpha VFX texture.")
    p_vfx.add_argument("preset", choices=("shockwave_ring", "star_flare", "radial_glow", "wind_ribbon", "spark_burst"))
    p_vfx.add_argument("output", help="Output PNG path")
    p_vfx.add_argument("--size", type=int, default=512)
    p_vfx.add_argument("--seed", type=int, default=42)

    p_loop = sub.add_parser("sfx-loop", help="Create a seamless equal-power crossfaded WAV loop (auto-BPM search for music).")
    p_loop.add_argument("source", help="Source audio path")
    p_loop.add_argument("output", help="Output WAV path")
    p_loop.add_argument("--length", type=float, default=16.0)
    p_loop.add_argument("--xfade", type=float, default=None)
    p_loop.add_argument("--start", type=float, default=0.0)
    p_loop.add_argument("--bpm", type=float, default=None)
    p_loop.add_argument("--bars", type=int, default=None)
    p_loop.add_argument("--no-search", action="store_true", help="Disable auto-BPM musical seam search")
    p_loop.add_argument("--preview", action="store_true", help="Also write <out>_preview.wav (2x loop) to hear the seam")

    p_aud = sub.add_parser("sfx-audition", help="Generate an interactive HTML listening board for an audio folder.")
    p_aud.add_argument("folder", help="Folder containing WAV/MP3/OGG files")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "cutout":
        res = make_sticker_cutout(
            args.input,
            args.output,
            size=args.size,
            tolerance=args.tolerance,
            outline_px=args.outline,
            outline_color=args.outline_color,
            shadow=not args.no_shadow,
            despill=not args.no_despill,
            erode_px=args.erode,
        )
    elif args.command == "vfx-tex":
        res = generate_vfx_texture(args.preset, args.output, size=args.size, seed=args.seed)
    elif args.command == "sfx-loop":
        res = make_seamless_loop(
            args.source,
            args.output,
            length_sec=args.length,
            xfade_sec=args.xfade,
            start_sec=args.start,
            bpm=args.bpm,
            bars=args.bars,
            search=not args.no_search,
            preview=args.preview,
        )
    elif args.command == "sfx-audition":
        res = build_audition_page(args.folder)
    else:
        return 1
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
