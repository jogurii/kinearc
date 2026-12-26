#!/usr/bin/env python3
"""
shot_check.py - Reject a weak storyboard before anything is animated, then compare it with the pictures.

    kinearc shots shot_plan.json                          the plan alone, at Gate 1
    kinearc shots shot_plan.json --video animatic.mp4     the plan and what is really on screen

shot_plan.json: {"hero": "a red dot", "shots": [{"start": 0, "end": 2, "hero_as": "the dot of the i", "action": "drops and
presses the letter flat", "place": "white page", "framing": "wide", "hero_size": 0.07, "cause": "opening"}]}
hero_as is what the hero is in that shot. hero_size is its thinner side divided by the short side of the frame.
cause is what turns the previous shot into this one.

With --video it also writes shots.png, one frame of every shot side by side. A plan can claim a change the picture does
not show, so two neighbouring shots that look the same fail even when their descriptions differ.
It also counts hard cuts: more than one per ten seconds fails, because the hero should travel into the next shot while the
rest leaves and arrives around it. Put "cuts": "hard" next to "shots" when the owner wants a cut style.
Passing means the known faults are absent. Whether the idea is good is for the owner.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import cv2
import numpy as np

NEEDED = ("start", "end", "hero_as", "action", "place", "framing", "hero_size", "cause")
THIN = 0.03  # below this the hero reads as a line on a phone
THIN_TIME = 0.2  # share of the piece that may have such a hero
SAME_COLOUR = 15.0  # mean distance of 18x32 thumbnails in 8-bit Lab
SAME_SHAPE = 0.35  # 1 - overlap of what stands out from the background

MIN_MEAN_SHOT = 1.4  # seconds; below this movements are replaced before they settle
CUT_STEP = 18.0  # mean change of 8-bit pixels between two frames
CUTS_PER_10S = 1.0


def _key(value: object) -> str:
    return " ".join(str(value).lower().split())


def check_plan(shots: list[dict]) -> list[dict]:
    if not shots:
        raise ValueError("The storyboard has no shots.")
    issues = []

    def add(code: str, message: str) -> None:
        issues.append({"code": code, "message": message})

    for n, s in enumerate(shots, 1):
        gone = [k for k in NEEDED if s.get(k) is None or not str(s[k]).strip()]
        if gone:
            add("MISSING", f"Shot {n} does not say: {', '.join(gone)}.")
    if issues:
        return issues
    for n, s in enumerate(shots, 1):
        if not float(s["end"]) > float(s["start"]):
            raise ValueError(f"Shot {n} ends before it starts.")
        if not 0 < float(s["hero_size"]) <= 1:
            raise ValueError(f"Shot {n}: hero_size is a share of the frame, between 0 and 1.")
    for n, (a, b) in enumerate(zip(shots, shots[1:]), 1):
        if abs(float(a["end"]) - float(b["start"])) > 0.02:
            add("GAP", f"Shot {n} ends at {a['end']} s and shot {n + 1} starts at {b['start']} s.")
        if all(_key(a[k]) == _key(b[k]) for k in ("place", "framing", "hero_as")):
            add("SAME_FRAMING", f"Shots {n} and {n + 1} share one place and framing while the hero stays the same. Change the framing, the place or the hero's job.")

    jobs = [_key(s["hero_as"]) for s in shots]
    run = 1
    for n in range(1, len(jobs) + 1):
        if n < len(jobs) and jobs[n] == jobs[n - 1]:
            run += 1
            continue
        if run > 2:
            add("HERO_UNCHANGED", f'The hero is "{shots[n - 1]["hero_as"]}" in shots {n - run + 1} to {n}. Give it a new job.')
        run = 1
    if len(shots) >= 4 and len(set(jobs)) * 2 < len(jobs):
        add("ONE_IDEA", f"The hero has {len(set(jobs))} job(s) in {len(jobs)} shots. At least half of the shots need their own.")

    length = [float(s["end"]) - float(s["start"]) for s in shots]
    sizes = [float(s["hero_size"]) for s in shots]
    if sum(length) >= 6 and sum(length) / len(shots) < MIN_MEAN_SHOT:
        add("RUSHED", f"Shots last {sum(length) / len(shots):.1f} s on average. Drop the weakest ones so that movements can settle.")
    thin = [n for n, v in enumerate(sizes, 1) if v < THIN]
    if sum(length[n - 1] for n in thin) > THIN_TIME * sum(length):
        add("HERO_THIN", f"The hero is thinner than {THIN:.0%} of the frame in shots {thin}. Move closer or make it bigger.")
    if len(shots) >= 4 and max(sizes) < 1.5 * min(sizes):
        add("ONE_SIZE", "The hero keeps nearly one size. Vary the distance.")
    return issues


def read_shots(video: str, shots: list[dict]) -> list[list[np.ndarray]]:
    """Three small frames of every shot, away from the cuts."""
    cap = cv2.VideoCapture(video)
    if not cap.isOpened():
        raise ValueError(f"Cannot read {video}")
    out = []
    for n, s in enumerate(shots, 1):
        frames = []
        for part in (0.3, 0.55, 0.8):
            at = float(s["start"]) + part * (float(s["end"]) - float(s["start"]))
            cap.set(cv2.CAP_PROP_POS_MSEC, at * 1000)
            ok, f = cap.read()
            if not ok:
                raise ValueError(f"Shot {n} lies outside the video (no frame at {at:.2f} s).")
            k = 384 / max(f.shape[:2])
            frames.append(cv2.resize(f, None, fx=k, fy=k, interpolation=cv2.INTER_AREA))
        out.append(frames)
    cap.release()
    return out


def hard_cuts(video: str) -> tuple[list[float], float]:
    """Times where the picture is replaced within one frame, and the length of the video."""
    cap = cv2.VideoCapture(video)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    steps, last = [], None
    while True:
        ok, f = cap.read()
        if not ok:
            break
        f = cv2.resize(f, (90, 160), interpolation=cv2.INTER_AREA).astype(np.int16)
        if last is not None:
            steps.append(float(np.abs(f - last).mean()))
        last = f
    cap.release()
    d = np.array(steps)
    cuts = [k + 1 for k in range(3, len(d) - 3) if d[k] > CUT_STEP and d[k] > 3 * max(*d[k - 3 : k], *d[k + 1 : k + 4])]
    return [round(k / fps, 2) for k in cuts], (len(d) + 1) / fps


def _features(f: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    lab = cv2.cvtColor(f, cv2.COLOR_BGR2LAB).astype(np.float32)
    small = cv2.resize(lab, (18, 32) if f.shape[0] >= f.shape[1] else (32, 18), interpolation=cv2.INTER_AREA)
    back = np.median(lab.reshape(-1, 3), 0)
    stands_out = (np.linalg.norm(lab - back, axis=2) > 25).astype(np.float32)
    return small, cv2.GaussianBlur(stands_out, (0, 0), 5)


def same_pictures(frames: list[list[np.ndarray]]) -> list[int]:
    """Numbers of the shots that look like the shot after them."""
    feats = [[_features(f) for f in shot] for shot in frames]
    out = []
    for n, (a, b) in enumerate(zip(feats, feats[1:]), 1):
        for (ca, sa), (cb, sb) in ((x, y) for x in a for y in b):
            colour = np.linalg.norm(ca - cb, axis=2).mean()
            shape = 1 - np.minimum(sa, sb).sum() / max(float(np.maximum(sa, sb).sum()), 1e-6)
            if colour < SAME_COLOUR and shape < SAME_SHAPE:
                out.append(n)
                break
    return out


def write_sheet(path: Path, frames: list[list[np.ndarray]]) -> None:
    tiles = []
    for n, shot in enumerate(frames, 1):
        t = cv2.copyMakeBorder(shot[1], 28, 6, 3, 3, cv2.BORDER_CONSTANT, value=(255, 255, 255))
        cv2.putText(t, str(n), (6, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2, cv2.LINE_AA)
        tiles.append(t)
    cols = min(8, len(tiles))
    tiles += [np.full_like(tiles[0], 255)] * (-len(tiles) % cols)
    cv2.imwrite(str(path), np.vstack([np.hstack(tiles[i : i + cols]) for i in range(0, len(tiles), cols)]))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="kinearc shots", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("shots", help="shot_plan.json")
    ap.add_argument("--video", help="Animatic or render to compare with the plan")
    ap.add_argument("--out_dir", default=".kinearc_analysis")
    a = ap.parse_args(argv)
    plan = json.loads(Path(a.shots).read_text(encoding="utf-8-sig"))
    shots = plan["shots"]
    issues = check_plan(shots)
    res = {"shots": len(shots), "pictures_compared": False}
    if a.video and not any(i["code"] == "MISSING" for i in issues):
        frames = read_shots(a.video, shots)
        for n in same_pictures(frames):
            issues.append({"code": "SAME_PICTURE", "message": f"Shots {n} and {n + 1} look the same on screen."})
        cuts, seconds = hard_cuts(a.video)
        if plan.get("cuts") != "hard" and len(cuts) > max(1.0, CUTS_PER_10S * seconds / 10):
            issues.append({"code": "HARD_CUTS", "message": f"The picture is replaced within one frame at {', '.join(map(str, cuts))} s. Carry the hero across and let the rest leave and arrive (references/flowing-transitions.md)."})
        out = Path(a.out_dir)
        out.mkdir(parents=True, exist_ok=True)
        write_sheet(out / "shots.png", frames)
        res.update(pictures_compared=True, hard_cuts=cuts, sheet=str(out / "shots.png"))
    print(json.dumps({"passed": not issues, **res, "issues": issues}, indent=1, ensure_ascii=False))
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
