#!/usr/bin/env python3
"""
sprite_prep.py - Chroma-Key Despill, Connected-Component Split & Head/Foot Anchor Normalization.

Uses OpenCV (cv2) + NumPy (zero extra dependencies beyond core kinearc).
Turns a flat-color-background character/prop sprite sheet into individual transparent PNGs
aligned by head-centroid X and foot-baseline Y on a uniform aspect-preserving canvas.
Prevents horizontal pose twitching, vertical hopping, and aspect-ratio squashing in 2D-in-3D scenes.

Usage:
  python sprite_prep.py --in sheet.png --out-dir out_poses/ --names idle,talk,laugh,point --size 256
  python sprite_prep.py --self-test
"""

from __future__ import annotations

import argparse
from collections import deque
from pathlib import Path
import tempfile

import cv2
import numpy as np


def _read_rgba(path: Path) -> np.ndarray:
    raw = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if raw is None:
        raise FileNotFoundError(f"Could not read image: {path}")
    if raw.ndim == 2:
        rgba = cv2.cvtColor(raw, cv2.COLOR_GRAY2RGBA)
    elif raw.shape[2] == 3:
        rgba = cv2.cvtColor(raw, cv2.COLOR_BGR2RGBA)
    else:
        rgba = cv2.cvtColor(raw, cv2.COLOR_BGRA2RGBA)
    return rgba


def _write_rgba(path: Path, rgba: np.ndarray) -> None:
    bgra = cv2.cvtColor(rgba, cv2.COLOR_RGBA2BGRA)
    if not cv2.imwrite(str(path), bgra):
        raise OSError(f"Failed to write PNG: {path}")


def chroma_key_despill(
    rgba: np.ndarray,
    *,
    key_mode: str = "auto",
    tolerance: float = 55.0,
) -> np.ndarray:
    """Remove solid chroma background (auto corner sample or green/magenta) and despill edges."""
    img = rgba.astype(np.float32).copy()
    h, w, _ = img.shape
    r, g, b, a = img[:, :, 0], img[:, :, 1], img[:, :, 2], img[:, :, 3]

    if key_mode == "green":
        bg = np.array([0.0, 255.0, 0.0], dtype=np.float32)
    elif key_mode == "magenta":
        bg = np.array([255.0, 0.0, 255.0], dtype=np.float32)
    else:
        corners = np.array([img[0, 0, :3], img[0, w - 1, :3], img[h - 1, 0, :3], img[h - 1, w - 1, :3]])
        bg = np.median(corners, axis=0)

    dist = np.sqrt((r - bg[0]) ** 2 + (g - bg[1]) ** 2 + (b - bg[2]) ** 2)
    is_green_bg = bg[1] > max(bg[0], bg[2]) + 40.0
    if is_green_bg:
        bg_candidate = (dist < tolerance) | ((g - np.maximum(r, b)) > 55.0)
    else:
        bg_candidate = dist < tolerance

    visited = np.zeros((h, w), dtype=bool)
    q: deque[tuple[int, int]] = deque()
    for x in range(w):
        if bg_candidate[0, x]:
            visited[0, x] = True
            q.append((0, x))
        if bg_candidate[h - 1, x]:
            visited[h - 1, x] = True
            q.append((h - 1, x))
    for y in range(h):
        if bg_candidate[y, 0] and not visited[y, 0]:
            visited[y, 0] = True
            q.append((y, 0))
        if bg_candidate[y, w - 1] and not visited[y, w - 1]:
            visited[y, w - 1] = True
            q.append((y, w - 1))

    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not visited[ny, nx] and bg_candidate[ny, nx]:
                visited[ny, nx] = True
                q.append((ny, nx))

    a[visited] = 0.0
    if is_green_bg:
        max_rb = np.maximum(r, b)
        spill = (~visited) & (g > max_rb + 12.0)
        g[spill] = np.minimum(g[spill], max_rb[spill] + 8.0)

    out = np.stack([r, g, b, a], axis=-1)
    return np.clip(out, 0, 255).astype(np.uint8)


def split_horizontal_components(rgba: np.ndarray, *, min_area: int = 64) -> list[tuple[int, int, int, int]]:
    """Find left-to-right bounding boxes of opaque foreground figures using vertical alpha projection."""
    alpha = rgba[:, :, 3] > 16
    col_has = alpha.any(axis=0)
    spans: list[tuple[int, int]] = []
    in_span = False
    start = 0
    for x, has in enumerate(col_has):
        if has and not in_span:
            in_span = True
            start = x
        elif not has and in_span:
            in_span = False
            spans.append((start, x))
    if in_span:
        spans.append((start, len(col_has)))

    boxes: list[tuple[int, int, int, int]] = []
    for x0, x1 in spans:
        sub = alpha[:, x0:x1]
        if int(sub.sum()) < min_area:
            continue
        ys = np.where(sub.any(axis=1))[0]
        if len(ys) == 0:
            continue
        boxes.append((x0, int(ys[0]), x1, int(ys[-1]) + 1))
    return boxes


def normalize_pose_canvas(
    crop_rgba: np.ndarray,
    *,
    canvas_size: int = 256,
    target_height: int | None = None,
    foot_margin: int = 10,
) -> np.ndarray:
    """Scale preserving aspect ratio and anchor by head-centroid X and foot-baseline Y."""
    alpha = crop_rgba[:, :, 3] > 16
    ys, xs = np.where(alpha)
    if len(ys) == 0:
        return np.zeros((canvas_size, canvas_size, 4), dtype=np.uint8)

    y0, y1 = int(ys.min()), int(ys.max()) + 1
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    tight = crop_rgba[y0:y1, x0:x1]

    tight_alpha = tight[:, :, 3] > 16
    th, tw = tight_alpha.shape
    head_slice = tight_alpha[: max(1, int(round(th * 0.25))), :]
    _, hxs = np.where(head_slice)
    head_cx = float(hxs.mean()) if len(hxs) > 0 else tw / 2.0

    max_h = target_height if target_height is not None else int(round(canvas_size * 0.86))
    scale = min(max_h / max(1, th), (canvas_size * 0.90) / max(1, tw))
    new_w = max(1, int(round(tw * scale)))
    new_h = max(1, int(round(th * scale)))
    resized = cv2.resize(tight, (new_w, new_h), interpolation=cv2.INTER_NEAREST)

    scaled_head_cx = head_cx * scale
    paste_x = int(round(canvas_size / 2.0 - scaled_head_cx))
    paste_x = max(0, min(canvas_size - new_w, paste_x))
    paste_y = max(0, canvas_size - foot_margin - new_h)

    canvas = np.zeros((canvas_size, canvas_size, 4), dtype=np.uint8)
    canvas[paste_y : paste_y + new_h, paste_x : paste_x + new_w] = resized
    return canvas


def process_sheet(
    in_path: Path,
    out_dir: Path,
    *,
    names: list[str] | None = None,
    key_mode: str = "auto",
    tolerance: float = 55.0,
    canvas_size: int = 256,
) -> list[Path]:
    rgba = _read_rgba(in_path)
    keyed = chroma_key_despill(rgba, key_mode=key_mode, tolerance=tolerance)
    boxes = split_horizontal_components(keyed)
    if not boxes:
        raise ValueError(f"No opaque sprites detected in {in_path}")

    out_dir.mkdir(parents=True, exist_ok=True)
    max_raw_h = max(b[3] - b[1] for b in boxes)
    scale_ref = min((canvas_size * 0.86) / max(1, max_raw_h), 10.0)

    written: list[Path] = []
    for idx, (x0, y0, x1, y1) in enumerate(boxes):
        pose_h = int(round((y1 - y0) * scale_ref))
        crop = keyed[y0:y1, x0:x1]
        norm = normalize_pose_canvas(crop, canvas_size=canvas_size, target_height=pose_h)
        stem = names[idx] if (names and idx < len(names)) else f"pose_{idx + 1:02d}"
        out_file = out_dir / f"{stem}.png"
        _write_rgba(out_file, norm)
        written.append(out_file)
    return written


def run_self_test() -> int:
    w, h = 200, 100
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    arr[:, :, 1] = 255
    arr[:, :, 3] = 255
    arr[20:85, 35:55] = [200, 120, 90, 255]
    arr[20:85, 135:155] = [200, 120, 90, 255]
    arr[42:52, 115:135] = [200, 120, 90, 255]

    with tempfile.TemporaryDirectory() as td:
        sheet = Path(td) / "sheet.png"
        out_dir = Path(td) / "poses"
        _write_rgba(sheet, arr)
        files = process_sheet(sheet, out_dir, names=["idle", "point"], canvas_size=128)
        assert len(files) == 2
        p1 = _read_rgba(files[0])[:, :, 3] > 0
        p2 = _read_rgba(files[1])[:, :, 3] > 0
        def head_x(mask: np.ndarray) -> float:
            ys = np.where(mask.any(axis=1))[0]
            top = mask[ys[0] : ys[0] + max(1, (ys[-1] - ys[0]) // 4), :]
            return float(np.where(top)[1].mean())
        assert abs(head_x(p1) - head_x(p2)) <= 2.5
    print("[sprite_prep] self-test passed (chroma despill + head-centroid alignment verified)")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Chroma-key and anchor-normalize multi-frame sprite sheets.")
    parser.add_argument("--in", dest="in_path", help="Input sprite sheet image path")
    parser.add_argument("--out-dir", help="Output directory for individual normalized PNG poses")
    parser.add_argument("--names", help="Comma-separated output names (e.g. idle,talk,laugh,point)")
    parser.add_argument("--key", choices=("auto", "green", "magenta"), default="auto", help="Chroma key mode")
    parser.add_argument("--tolerance", type=float, default=55.0, help="RGB distance tolerance (default 55)")
    parser.add_argument("--size", type=int, default=256, help="Uniform square output canvas size (default 256)")
    parser.add_argument("--self-test", action="store_true", help="Run built-in self-test")
    args = parser.parse_args()

    if args.self_test:
        return run_self_test()
    if not args.in_path or not args.out_dir:
        parser.error("--in and --out-dir are required unless --self-test is passed.")

    names = [n.strip() for n in args.names.split(",") if n.strip()] if args.names else None
    written = process_sheet(
        Path(args.in_path),
        Path(args.out_dir),
        names=names,
        key_mode=args.key,
        tolerance=args.tolerance,
        canvas_size=args.size,
    )
    print(f"[sprite_prep] Exported {len(written)} normalized poses -> {args.out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
