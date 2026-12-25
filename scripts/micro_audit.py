#!/usr/bin/env python3
"""
micro_audit.py - Find every small difference between two versions of a video, at full size, on every frame.
Use it on a reference and its clone, or on the approved version and a new render to see what changed.

    kinearc micro-audit ref.mp4 clone.mp4 [--top 48]
    kinearc micro-audit ref.mp4 clone.mp4 --loupe 113,114,115 --box 600,500,860,815
    kinearc micro-audit approved.mp4 new.mp4 --expect 3-5.5,8-9    fails when anything else changed

Whole-frame averages hide a missing bob or an unblurred dot. This splits each frame into 24 px cells and scores:
  content  pixels with no match within 2 px (holes, missing or extra parts, wrong colour)
  shift    sub-pixel offset left after the slow drift is removed (a bounce that is not followed)
  blur     edge energy ratio per axis (motion blur missing or too strong)
Writes micro_audit.json and micro_audit.png (reference on top, clone below, worst findings in time order).
"""

from __future__ import annotations

import argparse
from collections import deque
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
import json
from multiprocessing import get_context
from multiprocessing.shared_memory import SharedMemory
import os
from pathlib import Path
import subprocess
import sys

import cv2
import numpy as np

CELL = 24
WEIGHT = {"content": 1 / 2.5, "shift": 1 / 1.6, "blur": 1 / 1.2}
LIMIT = {"content": 0.12, "shift": 0.6, "blur": 0.5}


def _stream(path: str) -> dict:
    if not Path(path).is_file():
        raise FileNotFoundError(f"Video not found: {path}")
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate,color_space", "-of", "json", path],
        capture_output=True, text=True, encoding="utf-8",
    )
    streams = json.loads(out.stdout or "{}").get("streams")
    if not streams:
        raise RuntimeError(f"No video stream in {path}")
    return streams[0]


def probe(path: str) -> tuple[int, int, str]:
    s = _stream(path)
    return int(s["width"]), int(s["height"]), s["r_frame_rate"]


def _untagged_hd(path: str) -> bool:
    s = _stream(path)
    return s.get("color_space", "unknown") == "unknown" and min(int(s["width"]), int(s["height"])) >= 720


def frames(path: str, w: int, h: int, rate: str):
    """Yield BGR frames at the reference's size and frame rate."""
    # ffmpeg reads untagged video as BT.601, players read untagged HD as BT.709
    matrix = ":in_color_matrix=bt709" if _untagged_hd(path) else ""
    proc = subprocess.Popen(
        ["ffmpeg", "-nostdin", "-v", "error", "-i", path, "-vf", f"fps={rate},scale={w}:{h}:flags=area{matrix},format=bgr24", "-f", "rawvideo", "-"],
        stdout=subprocess.PIPE,
    )
    try:
        while len(raw := proc.stdout.read(w * h * 3)) == w * h * 3:
            yield np.frombuffer(raw, np.uint8).reshape(h, w, 3)
    finally:
        proc.stdout.close()
        proc.terminate()
        proc.wait()


def _cells(a: np.ndarray, gw: int, gh: int) -> np.ndarray:
    return cv2.resize(a.astype(np.float32), (gw, gh), interpolation=cv2.INTER_AREA) * CELL * CELL


def _maps(ref: np.ndarray, clone: np.ndarray, top: int, bottom: int, gw: int, gh: int) -> np.ndarray:
    """Cell sums for rows top..bottom. The strip carries 8 px of context for the filters."""
    h = ref.shape[0]
    a, b = max(0, top - 8), min(h, bottom + 8)
    p, q = ref[a:b], clone[a:b]
    inner = slice(top - a, bottom - a)
    near = np.ones((5, 5), np.uint8)

    def unmatched(u, v):
        x, y, z = cv2.split(cv2.max(cv2.subtract(v, cv2.dilate(u, near)), cv2.subtract(cv2.erode(u, near), v)))
        return cv2.max(cv2.max(x, y), z)

    miss = cv2.max(unmatched(p, q), unmatched(q, p)) > 38
    p, q = (cv2.GaussianBlur(cv2.cvtColor(v, cv2.COLOR_BGR2GRAY).astype(np.float32), (0, 0), 1.5) for v in (p, q))
    grad = lambda z: (cv2.Sobel(z, cv2.CV_32F, 1, 0, scale=0.125), cv2.Sobel(z, cv2.CV_32F, 0, 1, scale=0.125))
    (px, py), (qx, qy) = grad(p), grad(q)
    mx, my, d = (px + qx) / 2, (py + qy) / 2, q - p
    parts = (miss, mx * mx, my * my, mx * my, -mx * d, -my * d, px * px, qx * qx, py * py, qy * qy)
    return np.stack([_cells(v[inner], gw, gh) for v in parts])


def measure(ref: np.ndarray, clone: np.ndarray) -> np.ndarray:
    """Per-cell content, x shift, y shift, x blur, y blur for one frame pair."""
    h, w = ref.shape[:2]
    gw, gh = max(1, round(w / CELL)), max(1, round(h / CELL))
    rows = 4 if h == gh * CELL else gh  # strips fit the CPU cache; odd heights go in one piece
    maps = np.concatenate([_maps(ref, clone, y * CELL, min(h, (y + rows) * CELL) if rows < gh else h, gw, min(rows, gh - y)) for y in range(0, gh, rows)], 1)
    content = maps[0]
    xx, yy, xy, dx, dy, *e = (cv2.blur(v, (3, 3)) for v in maps[1:])
    xx, yy = xx + 60, yy + 60
    det = xx * yy - xy * xy
    sx, sy = (yy * dx - xy * dy) / det, (xx * dy - xy * dx) / det
    sx[xx < 900] = 0
    sy[yy < 900] = 0
    blur = [np.where(np.maximum(u, v) > 2500, np.log2((v + 150) / (u + 150)), 0) for u, v in ((e[0], e[1]), (e[2], e[3]))]
    return np.stack([content, np.clip(sx, -6, 6), np.clip(sy, -6, 6), *blur]).astype(np.float32)


def _attach(name: str, shape: tuple[int, int, int, int, int]) -> None:
    global _MEM, _SLOTS
    cv2.setNumThreads(1)
    _MEM = SharedMemory(name=name)
    _SLOTS = np.ndarray(shape, np.uint8, _MEM.buf)


def _measure_slot(i: int) -> np.ndarray:
    return measure(_SLOTS[i, 0], _SLOTS[i, 1])


def scan(ref: str, clone: str) -> tuple[np.ndarray, dict]:
    """Measure every frame pair. Frames go to worker processes through shared memory, so nothing is skipped or re-encoded."""
    w, h, rate = probe(ref)
    a, b = frames(ref, w, h, rate), frames(clone, w, h, rate)
    workers = max(2, min(8, (os.cpu_count() or 4) - 3))
    shape = (workers * 2, 2, h, w, 3)
    mem = SharedMemory(create=True, size=int(np.prod(shape)))
    slots = np.ndarray(shape, np.uint8, mem.buf)
    out, waiting, free, n_ref, n_clone = [], deque(), deque(range(shape[0])), 0, 0

    def collect() -> None:
        job, i = waiting.popleft()
        out.append(job.result())
        free.append(i)

    try:
        # A forked worker can inherit a held OpenCV lock and wait forever, so every worker starts clean.
        with ProcessPoolExecutor(workers, get_context("spawn"), _attach, (mem.name, shape)) as pool:
            while True:
                p, q = next(a, None), next(b, None)
                n_ref += p is not None
                n_clone += q is not None
                if p is None or q is None:
                    break
                if not free:
                    collect()
                i = free.popleft()
                slots[i, 0], slots[i, 1] = p, q
                waiting.append((pool.submit(_measure_slot, i), i))
            while waiting:
                collect()
    finally:
        del slots
        mem.close()
        mem.unlink()
    n_ref += sum(1 for _ in a)
    n_clone += sum(1 for _ in b)
    if len(out) < 2:
        raise ValueError("Both videos need at least 2 frames.")
    num, den = (int(v) for v in rate.split("/"))
    return np.array(out), {"width": w, "height": h, "fps": num / den, "frames_ref": n_ref, "frames_clone": n_clone}


def _over_time(v: np.ndarray, reach: int, fn) -> np.ndarray:
    pad = np.pad(v, ((reach, reach), (0, 0), (0, 0)), "edge")
    return fn(np.lib.stride_tricks.sliding_window_view(pad, 2 * reach + 1, axis=0), -1)


def _spread(v: np.ndarray, size: int) -> np.ndarray:
    return np.stack([cv2.dilate(f, np.ones((size, size), np.uint8)) for f in v])


def find(z: np.ndarray, w: int, h: int, most: int = 2500) -> list[dict]:
    """Local peaks in time and space, each with its own frame range."""
    content, sx, sy, bx, by = (z[:, i] for i in range(5))
    drift = lambda a: _over_time(a[::3], min(7, max(1, len(a[::3]) - 1)), np.median).repeat(3, 0)[: len(a)]
    dx, dy = sx - drift(sx), sy - drift(sy)
    shift = np.where(_spread(content, 3) > 60, 0, np.maximum(np.hypot(dx, dy) * 1.5, np.hypot(sx, sy)))
    blur = np.where(np.abs(bx) > np.abs(by), bx, by)
    blur = np.where((_spread(content, 3) > 25) & (np.abs(blur) > 3), 0, blur)
    smooth = lambda a: _over_time(a, 1, np.mean)
    scores = {"content": smooth(content) / 40, "shift": smooth(shift), "blur": np.abs(smooth(blur))}
    cw, ch = w / z.shape[3], h / z.shape[2]
    out = []
    for kind, v in scores.items():
        v = v.astype(np.float32)
        peak = np.argwhere((v == _over_time(_spread(v, 7), 8, np.max)) & (v > LIMIT[kind]))
        kept: list[np.ndarray] = []
        for p in peak[np.argsort(-v[tuple(peak.T)])]:
            if any(abs(p[0] - q[0]) <= 8 and max(abs(p[1] - q[1]), abs(p[2] - q[2])) <= 3 for q in kept):
                continue
            kept.append(p)
            f, y, x = (int(i) for i in p)
            top = v[f, y, x]
            a = b = f
            while a > 0 and v[a - 1, y, x] > top * 0.35:
                a -= 1
            while b < len(v) - 1 and v[b + 1, y, x] > top * 0.35:
                b += 1
            detail = {"shift": (dx, dy), "blur": (bx, by)}.get(kind)
            out.append({"kind": kind, "frame": f, "from": a, "to": b, "x": int((x + 0.5) * cw), "y": int((y + 0.5) * ch), "score": round(float(top), 2), "xy": [round(float(s[f, y, x]), 2) for s in detail] if detail else None})
            if len(kept) >= most:
                break
    return sorted(out, key=lambda k: -k["score"] * WEIGHT[k["kind"]])


def seconds_of(found: list[dict], fps: float) -> list[list[float]]:
    """Merged [start, end] ranges in which anything differs."""
    out: list[list[float]] = []
    for a, b in sorted((k["from"] / fps, (k["to"] + 1) / fps) for k in found):
        if out and a - out[-1][1] <= 0.25:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [[round(a, 2), round(b, 2)] for a, b in out]


def grab(path: str, want: set[int], w: int, h: int, rate: str) -> dict[int, np.ndarray]:
    out = {}
    for i, f in enumerate(frames(path, w, h, rate)):
        if i in want:
            out[i] = f
            if len(out) == len(want):
                break
    return out


def sheet(ref: str, clone: str, items: list[dict], out: Path, radius: int = 108, columns: int = 12) -> None:
    w, h, rate = probe(ref)
    want = {k["frame"] for k in items}
    with ThreadPoolExecutor(2) as pool:
        A, B = pool.map(lambda p: grab(p, want, w, h, rate), (ref, clone))
    r = min(radius, w // 2, h // 2)
    tiles = []
    for k in sorted(items, key=lambda k: k["frame"]):
        x, y = int(np.clip(k["x"], r, w - r)), int(np.clip(k["y"], r, h - r))
        crop = lambda img: cv2.resize(img[y - r : y + r, x - r : x + r], (150, 150), interpolation=cv2.INTER_AREA)
        t = np.vstack([crop(A[k["frame"]]), np.full((2, 150, 3), (0, 200, 255), np.uint8), crop(B[k["frame"]]), np.full((28, 150, 3), 40, np.uint8)])
        cv2.putText(t, f"{k['frame']} {k['kind']} {k['score']:.1f}", (2, 314), 0, 0.42, (255, 255, 255), 1, cv2.LINE_AA)
        cv2.putText(t, f"{k['x']},{k['y']}", (2, 327), 0, 0.36, (180, 180, 180), 1, cv2.LINE_AA)
        tiles.append(cv2.copyMakeBorder(t, 0, 0, 0, 3, cv2.BORDER_CONSTANT, value=(120, 120, 120)))
    columns = min(columns, len(tiles))
    while len(tiles) % columns:
        tiles.append(np.zeros_like(tiles[0]))
    _imwrite(out, np.vstack([np.hstack(tiles[i : i + columns]) for i in range(0, len(tiles), columns)]))


def loupe(ref: str, clone: str, numbers: list[int], box: tuple[int, int, int, int], out: Path, width: int = 220) -> None:
    """Reference, clone and 3x difference for a run of frames in one box."""
    w, h, rate = probe(ref)
    x0, y0, x1, y1 = box
    if not (0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h):
        raise ValueError(f"--box must lie inside {w}x{h}")
    A, B = (grab(p, set(numbers), w, h, rate) for p in (ref, clone))
    missing = [n for n in numbers if n not in A or n not in B]
    if missing:
        raise ValueError(f"Frames not in both videos: {missing}")
    size = (width, max(1, round(width * (y1 - y0) / (x1 - x0))))
    mode = cv2.INTER_AREA if width < x1 - x0 else cv2.INTER_NEAREST
    row = []
    for n in numbers:
        a, b = A[n][y0:y1, x0:x1], B[n][y0:y1, x0:x1]
        d = np.clip(cv2.absdiff(a, b).astype(int) * 3, 0, 255).astype(np.uint8)
        bar = np.full((3, width, 3), (0, 200, 255), np.uint8)
        t = np.vstack([cv2.resize(a, size, interpolation=mode), bar, cv2.resize(b, size, interpolation=mode), bar, cv2.resize(d, size, interpolation=mode)])
        cv2.putText(t, str(n), (4, 16), 0, 0.45, (0, 140, 255), 1, cv2.LINE_AA)
        row += [t, np.full((t.shape[0], 3, 3), 128, np.uint8)]
    _imwrite(out, np.hstack(row))


def _imwrite(path: Path, img: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(cv2.imencode(".png", img)[1].tobytes())


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="kinearc micro-audit", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("reference")
    ap.add_argument("clone")
    ap.add_argument("--out_dir", default=".kinearc_analysis")
    ap.add_argument("--top", type=int, default=48, help="Findings on the sheet")
    ap.add_argument("--loupe", help="Comma-separated frame numbers to magnify instead of scanning")
    ap.add_argument("--box", help="x0,y0,x1,y1 in reference pixels, for --loupe")
    ap.add_argument("--expect", help="Seconds that were meant to change, such as 3-5.5,8-9; anything else fails")
    a = ap.parse_args(argv)
    windows = [tuple(float(v) for v in part.split("-")) for part in a.expect.split(",")] if a.expect else []
    if any(len(v) != 2 or v[0] >= v[1] for v in windows):
        ap.error("--expect needs ranges such as 3-5.5,8-9")
    out = Path(a.out_dir)
    if a.loupe:
        if not a.box:
            ap.error("--loupe needs --box x0,y0,x1,y1")
        loupe(a.reference, a.clone, [int(v) for v in a.loupe.split(",")], tuple(int(v) for v in a.box.split(",")), out / "loupe.png")
        print(out / "loupe.png")
        return 0
    z, info = scan(a.reference, a.clone)
    found = find(z, info["width"], info["height"])
    info["totals"] = {k: {"count": sum(f["kind"] == k for f in found), "sum": round(sum(f["score"] for f in found if f["kind"] == k), 1)} for k in LIMIT}
    fps = info["fps"]
    info["changed_seconds"] = seconds_of(found, fps)
    stray = [k for k in found if not any(lo - 0.05 <= k["frame"] / fps <= hi + 0.05 for lo, hi in windows)] if windows else []
    if windows:
        info["unexpected_seconds"] = seconds_of(stray, fps)
        found = stray + [k for k in found if k not in stray]
    out.mkdir(parents=True, exist_ok=True)
    (out / "micro_audit.json").write_text(json.dumps({**info, "findings": found}), encoding="utf-8")
    picked: list[dict] = []
    for k in found:
        if len(picked) >= a.top:
            break
        if all(abs(k["frame"] - q["frame"]) > 5 or abs(k["x"] - q["x"]) > 150 or abs(k["y"] - q["y"]) > 150 for q in picked):
            picked.append(k)
    if picked:
        sheet(a.reference, a.clone, picked, out / "micro_audit.png")
    print(json.dumps(info))
    if info["frames_ref"] != info["frames_clone"]:
        print(f"[micro-audit] Length differs: {info['frames_ref']} reference frames, {info['frames_clone']} clone frames.")
    for k in picked[:20]:
        print(f"  {k['kind']:7} f{k['from']}-{k['to']} peak {k['frame']} at {k['x']},{k['y']} score {k['score']} {k['xy'] or ''}")
    return 1 if stray else 0


if __name__ == "__main__":
    sys.exit(main())
