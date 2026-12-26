#!/usr/bin/env python3
"""
beat_sync.py - Check that the picture moves when the music hits.

    kinearc beat-sync video.mp4 --hits hits.json
    kinearc beat-sync video.mp4                    hits are read from the video's own sound

hits.json is a list of seconds, {"kick": [seconds, ...], ...} from `kinearc song`, or a cues.json list.
The picture is split into about 144 cells. A hit is answered when something in a few of them starts, stops or turns sharply
at that moment, also while the rest keeps flowing. `match` is how often a hit scores above a moment between the hits:
0.5 is chance, approved pieces scored 0.77 to 0.89. It needs 8 hits or more to mean anything.
`weak` lists hits below the middle of the moments between hits. Also reports frozen frames and the loop seam.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from micro_audit import probe


MIN_MATCH = 0.65
MIN_HITS = 8


def motion(path: str) -> tuple[np.ndarray, float, float]:
    """Mean change of each cell per frame (frames x cells) on a small grey copy, frame rate, and last-to-first difference."""
    w, h, rate = probe(path)
    num, den = (int(v) for v in rate.split("/"))
    cols = max(1, round(12 * (w / h) ** 0.5))
    rows = max(1, round(144 / cols))
    sw, sh = cols * 12, rows * 12
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", path, "-vf", f"scale={sw}:{sh}:flags=area", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
    v = np.frombuffer(raw, np.uint8)
    v = v[: len(v) // (sw * sh) * sw * sh].reshape(-1, sh, sw)
    if len(v) < 3:
        raise ValueError(f"{path} has fewer than 3 frames.")
    cells = np.zeros((len(v), rows * cols), np.float32)
    for i in range(1, len(v)):
        cells[i] = np.abs(v[i].astype(np.int16) - v[i - 1]).reshape(rows, 12, cols, 12).mean((1, 3)).ravel()
    return cells, num / den, float(np.abs(v[-1].astype(np.int16) - v[0]).mean())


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


def turns(cells: np.ndarray, fps: float) -> np.ndarray:
    """How sharply the motion of each cell changes at each frame: the 50 ms after it against the 50 ms before."""
    n = max(1, round(0.05 * fps))
    total = np.cumsum(np.vstack([np.zeros((1, cells.shape[1])), cells]), axis=0)
    out = np.zeros_like(cells)
    for m in range(n, len(cells) - n):
        out[m] = np.abs(np.log(((total[m + n] - total[m]) / n + 0.6) / ((total[m] - total[m - n]) / n + 0.6)))
    return out


def check(cells: np.ndarray, fps: float, hits: dict[str, list[float]]) -> dict:
    top = max(1, round(0.04 * cells.shape[1]))
    best = lambda x: float(np.sort(x)[-top:].mean())
    turn = turns(cells, fps)
    early, late, edge, clear = round(fps / 60), round(3 * fps / 60), round(0.2 * fps), max(2, round(0.1 * fps))
    score = lambda c: best(turn[c - early : c + late].max(0))
    at = {g: [(t, c) for t in times if edge <= (c := round(t * fps)) < len(cells) - edge] for g, times in hits.items()}
    near = np.zeros(len(cells), bool)
    for t in (t for times in hits.values() for t in times):
        near[max(0, round(t * fps) - clear + 1) : round(t * fps) + clear] = True
    between = np.array([score(c) for c in range(edge, len(cells) - edge) if not near[c]])
    if len(between) < 10:  # hits everywhere: compare with the whole piece
        between = np.array([score(c) for c in range(edge, len(cells) - edge)])
    middle = float(np.median(between)) if len(between) else 0.0
    out = {}
    for group, found in at.items():
        if not found:
            continue
        scores = np.array([score(c) for _, c in found])
        reach = range(-round(fps / 15), round(fps / 15) + 1)
        off = [reach[int(np.argmax([best(turn[c + k]) for k in reach]))] for _, c in found]
        wins = [(np.mean(s > between) + np.mean(s == between) / 2) if len(between) else 0.5 for s in scores]
        out[group] = {
            "checked": len(found),
            "match": round(float(np.mean(wins)), 2),
            "median_offset_frames": float(np.median(off)),
            "weak": [round(t, 2) for (t, _), s in zip(found, scores) if s <= max(middle, 0.05)],
        }
    return out


def overall(groups: dict) -> dict:
    """All groups together, without hats, which a picture may leave alone."""
    g = [v for k, v in groups.items() if k not in ("hat", "hihat")] or list(groups.values())
    n = sum(v["checked"] for v in g)
    return {"checked": n, "match": round(sum(v["match"] * v["checked"] for v in g) / n, 2) if n else None}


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
    cells, fps, seam = motion(a.video)
    move = cells.mean(1)
    groups = check(cells, fps, hits)
    frozen = [i for i in range(1, len(move)) if move[i] == 0]
    res = {"frames": len(move), "fps": round(fps, 3), "overall": overall(groups), "groups": groups, "frozen_seconds": [round(i / fps, 2) for i in frozen[:60]], "frozen_count": len(frozen), "loop_seam": round(seam, 2), "typical_change": round(float(np.median(move[1:])), 2)}
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "beat_sync.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
