#!/usr/bin/env python3
"""
beat_sync.py - Check that the picture moves when the music hits.

    kinearc beat-sync video.mp4 --hits hits.json
    kinearc beat-sync video.mp4                    hits are read from the video's own sound

hits.json is a list of seconds, {"kick": [seconds, ...], ...} from `kinearc song`, or a cues.json list.
Reports, per group, how far the motion peak lies from each hit and which hits the picture ignores,
plus frozen frames and the loop seam. A hit counts as weak when motion near it stays under 1.5x the local median.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from micro_audit import probe


def motion(path: str) -> tuple[np.ndarray, float, float]:
    """Mean change per frame on a small grey copy, frame rate, and last-to-first difference."""
    w, h, rate = probe(path)
    num, den = (int(v) for v in rate.split("/"))
    k = min(1.0, 180 / min(w, h))
    sw, sh = max(2, round(w * k)), max(2, round(h * k))
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", path, "-vf", f"scale={sw}:{sh}:flags=area", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
    v = np.frombuffer(raw, np.uint8)
    v = v[: len(v) // (sw * sh) * sw * sh].reshape(-1, sh, sw)
    if len(v) < 3:
        raise ValueError(f"{path} has fewer than 3 frames.")
    diff = lambda a, b: float(np.abs(a.astype(np.int16) - b).mean())
    return np.array([0.0] + [diff(v[i], v[i - 1]) for i in range(1, len(v))]), num / den, diff(v[-1], v[0])


def read_hits(path: str) -> dict[str, list[float]]:
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if isinstance(data, dict) and isinstance(data.get("hits"), dict):
        data = data["hits"]
    if isinstance(data, dict) and "cues" in data:
        data = data["cues"]
    if isinstance(data, list):
        data = {"hits": [float(c["time"] if isinstance(c, dict) else c) for c in data]}
    if not data or not all(isinstance(v, list) for v in data.values()):
        raise ValueError(f"{path}: expected a list of times, groups of times, or cues.")
    return data


def check(move: np.ndarray, fps: float, hits: dict[str, list[float]]) -> dict:
    before, after, wide, near = (round(s * fps) for s in (7 / 60, 10 / 60, 25 / 60, 4 / 60))
    out = {}
    for group, times in hits.items():
        off, weak = [], []
        for t in times:
            c = round(t * fps)
            if c < before + 1 or c >= len(move) - after:
                continue
            s = move[c - before : c + after]
            off.append(int(np.argmax(s)) - before)
            if s.max() < 1.5 * np.median(move[max(0, c - wide) : c + wide]) or s.max() < 0.05:
                weak.append(round(t, 2))
        if off:
            out[group] = {"checked": len(off), "median_offset_frames": float(np.median(off)), "within_4_60ths": sum(abs(o) <= near for o in off), "weak": weak}
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="kinearc beat-sync", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--hits")
    ap.add_argument("--out_dir", default=".kinearc_analysis")
    a = ap.parse_args(argv)
    if a.hits:
        hits = read_hits(a.hits)
    else:
        from ear_check import sound_map

        hits = {k: v for k, v in sound_map(a.video)["hits"].items() if v}
    move, fps, seam = motion(a.video)
    frozen = [i for i in range(1, len(move)) if move[i] == 0]
    res = {"frames": len(move), "fps": round(fps, 3), "groups": check(move, fps, hits), "frozen_seconds": [round(i / fps, 2) for i in frozen[:60]], "frozen_count": len(frozen), "loop_seam": round(seam, 2), "typical_change": round(float(np.median(move[1:])), 2)}
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "beat_sync.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
