#!/usr/bin/env python3
"""Video-to-flipbook keying, density-ramp color grading, and VFX texture audit for kinearc.

Uses only OpenCV, NumPy, the Python standard library, and FFmpeg (zero extra dependencies).
Adapted from MIT-licensed concepts and keying math in kanaworksai-hue/effekseer-vfx-skill
(vfxkit/video.py and vfxkit/texture_audit.py). Produces straight-alpha RGBA flipbook sheets
(up to 4096 px) for HTML/Canvas/WebGL2 overlays and checks transparent cell borders.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import cv2
import numpy as np

FPS = 24

ELEMENT_RAMPS: dict[str, list[tuple[float, tuple[int, int, int]]]] = {
    "fire": [(0.0, (48, 8, 2)), (0.35, (210, 48, 8)), (0.72, (255, 168, 36)), (1.0, (255, 250, 228))],
    "ice": [(0.0, (10, 32, 72)), (0.38, (46, 148, 232)), (0.76, (164, 234, 255)), (1.0, (245, 253, 255))],
    "lightning": [(0.0, (24, 18, 86)), (0.4, (92, 138, 255)), (0.75, (196, 228, 255)), (1.0, (255, 255, 255))],
    "poison": [(0.0, (12, 38, 10)), (0.4, (56, 178, 38)), (0.76, (176, 246, 72)), (1.0, (240, 255, 210))],
    "dark": [(0.0, (16, 4, 28)), (0.42, (98, 24, 168)), (0.76, (192, 92, 255)), (1.0, (246, 224, 255))],
    "holy": [(0.0, (68, 42, 8)), (0.38, (232, 178, 42)), (0.75, (255, 236, 146)), (1.0, (255, 254, 240))],
    "water": [(0.0, (8, 38, 64)), (0.4, (28, 132, 206)), (0.76, (132, 222, 248)), (1.0, (240, 252, 255))],
    "wind": [(0.0, (28, 52, 48)), (0.42, (118, 204, 186)), (0.78, (206, 246, 236)), (1.0, (248, 255, 252))],
}


def _find_ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if not exe:
        raise RuntimeError("ffmpeg not found on PATH")
    return exe


def _decode_frames(video: Path, tmp: Path, fps: int = FPS) -> list[Path]:
    cmd = [_find_ffmpeg(), "-v", "error", "-i", str(video), "-vf", f"fps={fps}", str(tmp / "f_%05d.png")]
    subprocess.run(cmd, check=True)
    files = sorted(tmp.glob("f_*.png"))
    if not files:
        raise RuntimeError(f"no frames decoded from {video}")
    return files


def _read_rgb_float(path: Path) -> np.ndarray:
    bgr = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if bgr is None:
        raise RuntimeError(f"cannot read frame: {path}")
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0


def _read_rgba_float(path: Path) -> np.ndarray:
    img = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if img is None:
        raise RuntimeError(f"cannot read image: {path}")
    if img.ndim == 2:
        rgb = np.stack([img, img, img], axis=-1)
        alpha = np.full(img.shape + (1,), 255, dtype=img.dtype)
        rgba = np.concatenate([rgb, alpha], axis=-1)
    elif img.shape[2] == 3:
        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        alpha = np.full(img.shape[:2] + (1,), 255, dtype=img.dtype)
        rgba = np.concatenate([rgb, alpha], axis=-1)
    else:
        rgba = cv2.cvtColor(img, cv2.COLOR_BGRA2RGBA)
    return rgba.astype(np.float32) / 255.0


def _write_rgba(path: Path, rgba_float: np.ndarray) -> None:
    u8 = np.clip(rgba_float * 255.0 + 0.5, 0, 255).astype(np.uint8)
    bgra = cv2.cvtColor(u8, cv2.COLOR_RGBA2BGRA)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(path), bgra):
        raise RuntimeError(f"failed to write image: {path}")


def _key_black_frame(path: Path, floor: float, gain: float, dehaze: float) -> np.ndarray:
    img = _read_rgb_float(path)
    h, w = img.shape[:2]
    b = max(2, int(min(h, w) * 0.06))
    ring = np.concatenate(
        [img[:b].reshape(-1, 3), img[-b:].reshape(-1, 3), img[:, :b].reshape(-1, 3), img[:, -b:].reshape(-1, 3)]
    )
    haze = np.median(ring, axis=0) * dehaze
    img = np.clip((img - haze) / np.maximum(1.0 - haze, 1e-3), 0.0, 1.0)
    alpha = np.clip((img.max(axis=-1) - floor) / max(1.0 - floor, 1e-3) * gain, 0.0, 1.0) ** 0.9
    rgb = np.clip(img * gain / np.maximum(alpha, 1e-3)[..., None], 0.0, 1.0) * (alpha[..., None] > 0.002)
    return np.dstack([rgb, alpha])


def _save_contact_sheet(sheet_rgba: np.ndarray, path: Path, width: int = 1024, bg_rgb: tuple[int, int, int] = (95, 120, 150)) -> None:
    bg = np.empty(sheet_rgba.shape[:2] + (3,), dtype=np.float32)
    bg[..., 0] = bg_rgb[0] / 255.0
    bg[..., 1] = bg_rgb[1] / 255.0
    bg[..., 2] = bg_rgb[2] / 255.0
    alpha = sheet_rgba[..., 3:4]
    comp = sheet_rgba[..., :3] * alpha + bg * (1.0 - alpha)
    h, w = comp.shape[:2]
    out_h = max(1, round(width * h / w))
    resized = cv2.resize(comp, (width, out_h), interpolation=cv2.INTER_AREA if width < w else cv2.INTER_LANCZOS4)
    u8_bgr = cv2.cvtColor(np.clip(resized * 255.0 + 0.5, 0, 255).astype(np.uint8), cv2.COLOR_RGB2BGR)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(path), u8_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 88]):
        raise RuntimeError(f"failed to write contact sheet: {path}")


def video_to_flipbook(
    video: str | Path,
    output: str | Path,
    cols: int = 4,
    rows: int = 4,
    cell: int = 256,
    cell_h: int = 0,
    start: int = -1,
    end: int = -1,
    floor: float = 0.06,
    gain: float = 1.3,
    dehaze: float = 1.0,
    pad: float = 1.06,
    radius: float = 0.38,
    feather: float = 0.12,
    mask_power: float = 2.0,
    gutter: int = 6,
    contact_sheet: str | Path | None = None,
) -> dict[str, Any]:
    """Decode a black-background VFX clip into a straight-alpha RGBA flipbook sheet."""
    src = Path(video)
    out = Path(output)
    ch = cell_h or cell
    if not src.is_file():
        raise FileNotFoundError(f"video not found: {src}")
    if min(cols, rows) < 1 or cell < 32 or ch < 32 or gutter < 2:
        raise ValueError("need cols, rows >= 1, cells >= 32 px, and gutter >= 2 px")
    if cols * cell > 4096 or rows * ch > 4096:
        raise ValueError(f"sheet {cols * cell}x{rows * ch} exceeds 4096 px limit")

    inner_w, inner_h = cell - 2 * gutter, ch - 2 * gutter
    if inner_w < 16 or inner_h < 16:
        raise ValueError(f"gutter {gutter} is too large for cell size {cell}x{ch}")

    n = cols * rows
    tmp = Path(tempfile.mkdtemp(prefix="kinearc-vfb-"))
    try:
        files = _decode_frames(src, tmp, FPS)
        cover = []
        for f in files:
            gray = cv2.imread(str(f), cv2.IMREAD_GRAYSCALE)
            cover.append(float((gray.astype(np.float32) / 255.0 > floor + 0.04).mean()))
        cover_arr = np.array(cover)
        active = np.where(cover_arr > max(float(cover_arr.max()) * 0.02, 1e-4))[0]
        s = start if start >= 0 else (int(active[0]) if len(active) else 0)
        e = end if end >= 0 else (int(active[-1]) if len(active) else len(files) - 1)
        if s < 0 or e >= len(files) or e <= s:
            raise ValueError(f"invalid frame span {s}..{e} for clip with {len(files)} frames")

        pick = [round(s + i * (e - s) / max(n - 1, 1)) for i in range(n)]
        keyed = [_key_black_frame(files[i], floor, gain, dehaze) for i in pick]
        h, w = keyed[0].shape[:2]
        asp = ch / cell

        union = np.zeros((h, w), dtype=bool)
        for fr in keyed:
            union |= fr[..., 3] > 0.03
        ys, xs = np.where(union)
        if not len(xs):
            raise ValueError("no visible pixels in picked span; lower --floor or check the clip")

        cy, cx = (ys.min() + ys.max()) / 2.0, (xs.min() + xs.max()) / 2.0
        hw = max((xs.max() - xs.min()) / 2.0, (ys.max() - ys.min()) / 2.0 / asp) * pad
        hw = min(hw, w / 2.0, h / 2.0 / asp)
        cy = float(np.clip(cy, hw * asp, h - hw * asp))
        cx = float(np.clip(cx, hw, w - hw))
        hh = hw * asp
        x0, y0 = max(0, int(cx - hw)), max(0, int(cy - hh))
        x1, y1 = min(w, int(cx + hw)), min(h, int(cy + hh))

        wob = 0.04
        limit = 0.5 - 1.5 / min(inner_w, inner_h)
        eff_radius = min(radius, limit - wob - feather / 2.0)

        yy = np.linspace(0.0, 1.0, inner_h, dtype=np.float32)[:, None] * np.ones((1, inner_w), dtype=np.float32)
        xx = np.ones((inner_h, 1), dtype=np.float32) * np.linspace(0.0, 1.0, inner_w, dtype=np.float32)[None, :]
        rad = (np.abs(xx - 0.5) ** mask_power + np.abs(yy - 0.5) ** mask_power) ** (1.0 / mask_power)
        theta = np.arctan2(yy - 0.5, xx - 0.5)

        sheet = np.zeros((rows * ch, cols * cell, 4), dtype=np.float32)
        for k, fr in enumerate(keyed):
            crop = fr[y0:y1, x0:x1]
            interp = cv2.INTER_AREA if (crop.shape[1] > inner_w or crop.shape[0] > inner_h) else cv2.INTER_LANCZOS4
            resized = np.clip(cv2.resize(crop, (inner_w, inner_h), interpolation=interp), 0.0, 1.0)
            ph = k * 0.07
            wobble = wob * (
                0.47 * np.sin(5 * theta + 1.3 + ph)
                + 0.33 * np.sin(9 * theta + 4.1 - ph * 1.7)
                + 0.2 * np.sin(17 * theta + 0.6 + ph * 2.3)
            )
            mask = np.clip((eff_radius + wobble - rad) / max(feather, 1e-4) + 0.5, 0.0, 1.0)
            resized[..., 3] *= mask * mask * (3.0 - 2.0 * mask)
            r0, c0 = (k // cols) * ch + gutter, (k % cols) * cell + gutter
            sheet[r0 : r0 + inner_h, c0 : c0 + inner_w] = resized

        alpha_u8 = np.clip(sheet[..., 3] * 255.0 + 0.5, 0, 255).astype(np.uint8)
        bad_cells = []
        for k in range(n):
            r0, c0 = (k // cols) * ch, (k % cols) * cell
            border_max = max(
                int(alpha_u8[r0 : r0 + 2, c0 : c0 + cell].max()),
                int(alpha_u8[r0 + ch - 2 : r0 + ch, c0 : c0 + cell].max()),
                int(alpha_u8[r0 : r0 + ch, c0 : c0 + 2].max()),
                int(alpha_u8[r0 : r0 + ch, c0 + cell - 2 : c0 + cell].max()),
            )
            if border_max > 0:
                bad_cells.append(k)
        if bad_cells:
            raise ValueError(f"cell borders not transparent in cells {bad_cells[:8]}: raise --gutter or lower --radius")

        _write_rgba(out, sheet)
        if contact_sheet:
            _save_contact_sheet(sheet, Path(contact_sheet))

        return {
            "ok": True,
            "video": str(src),
            "output": str(out.resolve()),
            "grid": [cols, rows],
            "cell": [cell, ch],
            "sheet_size": [cols * cell, rows * ch],
            "frames_total": len(files),
            "frame_span": [s, e],
            "picked_frames": pick,
            "contact_sheet": str(Path(contact_sheet).resolve()) if contact_sheet else None,
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _eval_ramp(stops: list[tuple[float, tuple[int, int, int]]], x: np.ndarray) -> np.ndarray:
    out = np.zeros(x.shape + (3,), dtype=np.float32)
    for idx in range(len(stops) - 1):
        p0, c0 = stops[idx]
        p1, c1 = stops[idx + 1]
        t = np.clip((x - p0) / max(p1 - p0, 1e-5), 0.0, 1.0)
        sel = (x >= p0) & (x <= p1 if idx == len(stops) - 2 else x < p1)
        for ch_i in range(3):
            out[..., ch_i] = np.where(sel, (c0[ch_i] + (c1[ch_i] - c0[ch_i]) * t) / 255.0, out[..., ch_i])
    return out


def grade_flipbook(
    sheet_path: str | Path,
    output: str | Path,
    element: str = "fire",
    cols: int = 4,
    rows: int = 4,
    erode: float = 0.0,
    fade_tail: float = 0.25,
    cool_tail: float = 0.0,
) -> dict[str, Any]:
    """Recolor a flipbook by density ramp (dark rim -> body -> light -> hot core) and fade the tail."""
    if element not in ELEMENT_RAMPS:
        raise ValueError(f"unknown element {element!r}; choose from {sorted(ELEMENT_RAMPS)}")
    src = Path(sheet_path)
    out = Path(output)
    arr = _read_rgba_float(src)
    h, w = arr.shape[:2]
    cell_h, cell_w = h // rows, w // cols
    alpha = arr[..., 3].copy()
    lum = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]
    if erode > 0.0:
        alpha = np.clip((alpha - erode) / max(1.0 - erode, 1e-3), 0.0, 1.0)
    density = np.clip(alpha * (0.5 + 0.5 * lum), 0.0, 1.0)
    rgb = _eval_ramp(ELEMENT_RAMPS[element], density)

    n = cols * rows
    if fade_tail > 0.0 or cool_tail > 0.0:
        tail_start = int(n * (1.0 - max(fade_tail, cool_tail)))
        for k in range(tail_start, n):
            r0, c0 = (k // cols) * cell_h, (k % cols) * cell_w
            prog = (k - tail_start + 1) / max(n - tail_start, 1)
            if fade_tail > 0.0:
                alpha[r0 : r0 + cell_h, c0 : c0 + cell_w] *= max(0.0, 1.0 - prog)
            if cool_tail > 0.0:
                smoke = np.array([0.22, 0.22, 0.25], dtype=np.float32)
                mix = min(1.0, prog * cool_tail)
                rgb[r0 : r0 + cell_h, c0 : c0 + cell_w] = rgb[r0 : r0 + cell_h, c0 : c0 + cell_w] * (1.0 - mix) + smoke * mix

    res = np.dstack([np.clip(rgb, 0.0, 1.0), np.clip(alpha, 0.0, 1.0)])
    _write_rgba(out, res)
    return {
        "ok": True,
        "input": str(src.resolve()),
        "output": str(out.resolve()),
        "element": element,
        "grid": [cols, rows],
        "fade_tail": fade_tail,
        "cool_tail": cool_tail,
    }


def _cell_metrics(rgba: np.ndarray) -> dict[str, Any]:
    a = rgba[..., 3] if rgba[..., 3].min() < 0.999 else rgba[..., :3].mean(axis=2)
    mask = a > (8.0 / 255.0)
    ys, xs = np.where(mask)
    weight = float(a.sum())
    h, w = a.shape
    touches_border = bool(mask[0, :].any() or mask[-1, :].any() or mask[:, 0].any() or mask[:, -1].any())
    small: dict[str, float] = {}
    for sz in (64, 32):
        sub = cv2.resize(a, (sz, sz), interpolation=cv2.INTER_AREA if min(h, w) > sz else cv2.INTER_LINEAR)
        small[str(sz)] = round(float((sub > 0.1).mean()), 4)
    return {
        "coverage": round(float(mask.mean()), 4),
        "bbox": [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1] if len(xs) else None,
        "centroid": [
            round(float((a * np.indices((h, w))[1]).sum() / weight / w), 4),
            round(float((a * np.indices((h, w))[0]).sum() / weight / h), 4),
        ] if weight > 0 else None,
        "touches_border": touches_border,
        "small_coverage": small,
    }


def audit_texture(image_path: str | Path, cols: int = 0, rows: int = 0) -> dict[str, Any]:
    """Audit a VFX texture or flipbook sheet for border clipping, empty cells, and small-size readability."""
    src = Path(image_path)
    rgba = _read_rgba_float(src)
    h, w = rgba.shape[:2]
    warnings: list[str] = []
    if cols <= 0 or rows <= 0:
        metrics = _cell_metrics(rgba)
        if metrics["touches_border"]:
            warnings.append("visible pixels touch image border (may show hard quad edge)")
        if metrics["coverage"] < 0.01:
            warnings.append("texture is nearly empty (<1% coverage)")
        return {
            "ok": not warnings,
            "path": str(src.resolve()),
            "size": [w, h],
            "metrics": metrics,
            "warnings": warnings,
        }

    cw, ch = w // cols, h // rows
    border_cells: list[int] = []
    empty_cells: list[int] = []
    cells = []
    for k in range(cols * rows):
        r0, c0 = (k // cols) * ch, (k % cols) * cw
        cm = _cell_metrics(rgba[r0 : r0 + ch, c0 : c0 + cw])
        cells.append({"cell": k, **cm})
        if cm["touches_border"]:
            border_cells.append(k)
        if cm["coverage"] < 0.002:
            empty_cells.append(k)
    if border_cells:
        warnings.append(f"cells touching border: {border_cells}")
    if len(empty_cells) > (cols * rows) // 2:
        warnings.append(f"more than half of flipbook cells are empty: {empty_cells}")
    return {
        "ok": not warnings,
        "path": str(src.resolve()),
        "size": [w, h],
        "grid": [cols, rows],
        "border_cells": border_cells,
        "empty_cells": empty_cells,
        "warnings": warnings,
        "cells": cells,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="vfx_flipbook.py", description="Key, grade, and audit VFX flipbook overlays.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_fb = sub.add_parser("flipbook", help="Key a black-background video clip into a straight-alpha flipbook PNG.")
    p_fb.add_argument("video")
    p_fb.add_argument("output")
    p_fb.add_argument("--cols", type=int, default=4)
    p_fb.add_argument("--rows", type=int, default=4)
    p_fb.add_argument("--cell", type=int, default=256)
    p_fb.add_argument("--start", type=int, default=-1)
    p_fb.add_argument("--end", type=int, default=-1)
    p_fb.add_argument("--floor", type=float, default=0.06)
    p_fb.add_argument("--gain", type=float, default=1.3)
    p_fb.add_argument("--gutter", type=int, default=6)
    p_fb.add_argument("--contact", default=None)

    p_gr = sub.add_parser("grade", help="Density-ramp recolor a flipbook sheet and fade its tail.")
    p_gr.add_argument("sheet")
    p_gr.add_argument("output")
    p_gr.add_argument("--element", default="fire", choices=sorted(ELEMENT_RAMPS.keys()))
    p_gr.add_argument("--cols", type=int, default=4)
    p_gr.add_argument("--rows", type=int, default=4)
    p_gr.add_argument("--erode", type=float, default=0.0)
    p_gr.add_argument("--fade-tail", type=float, default=0.25)
    p_gr.add_argument("--cool-tail", type=float, default=0.0)

    p_au = sub.add_parser("audit", help="Audit a VFX texture or flipbook for border clipping and empty cells.")
    p_au.add_argument("image")
    p_au.add_argument("--cols", type=int, default=0)
    p_au.add_argument("--rows", type=int, default=0)
    p_au.add_argument("--strict", action="store_true", help="Exit with code 1 if any warning is reported")

    args = ap.parse_args(argv)
    if args.cmd == "flipbook":
        res = video_to_flipbook(
            args.video,
            args.output,
            cols=args.cols,
            rows=args.rows,
            cell=args.cell,
            start=args.start,
            end=args.end,
            floor=args.floor,
            gain=args.gain,
            gutter=args.gutter,
            contact_sheet=args.contact,
        )
    elif args.cmd == "grade":
        res = grade_flipbook(
            args.sheet,
            args.output,
            element=args.element,
            cols=args.cols,
            rows=args.rows,
            erode=args.erode,
            fade_tail=args.fade_tail,
            cool_tail=args.cool_tail,
        )
    else:
        res = audit_texture(args.image, cols=args.cols, rows=args.rows)
        print(json.dumps(res, indent=2))
        return 1 if (args.strict and not res["ok"]) else 0

    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
