#!/usr/bin/env python3
"""
song_sources.py - Check what every part of a song is made of, before the owner listens to it.

    kinearc song-check song_sources.json

The main way to make a song (references/song-from-reference.md, section 3b): dry one-shots from a local AI model for the
drums, one-shots layered with a synth for the melody, a synth for bass and chords. A machine that cannot run the model uses the next
way in that section: Colab, then licensed or recorded one-shots, then `kinearc song`. The last two need a written reason.

    {"song": "song.wav", "parts": [
      {"part": "kick", "role": "drums", "layers": [{"from": "one_shot", "file": "shots/kick_1.wav", "made_with": "local_ai"}]},
      {"part": "lead", "role": "melody", "layers": [{"from": "one_shot", "file": "shots/pluck_3.wav", "made_with": "local_ai"}, {"from": "synth", "with": "Surge XT"}]},
      {"part": "bass", "role": "bass", "layers": [{"from": "synth", "with": "Surge XT"}]}],
     "other_way": "Only when the main way was not followed: why, in one sentence."}

role: drums, melody, bass, chords, other, whole (one finished track).
from: one_shot (file, made_with), synth (with), code, model (with), licensed (with).
made_with: local_ai, colab, licensed, recorded.
Paths are relative to the JSON file.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys

MAIN = {"drums": {"one_shot"}, "melody": {"one_shot", "synth"}, "bass": {"synth"}, "chords": {"synth"}, "other": set(), "whole": {"one_shot", "synth"}}
SOURCES = {"one_shot": "file", "synth": "with", "code": None, "model": "with", "licensed": "with"}
MADE_WITH = ("local_ai", "colab", "licensed", "recorded")
MAX_ONE_SHOT = 5.0


def seconds(path: Path) -> float:
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    try:
        return float(p.stdout.strip())
    except ValueError:
        return 0.0


def check(path: str) -> dict:
    src = Path(path)
    data = json.loads(src.read_text(encoding="utf-8-sig"))
    problems, differs, makers = [], [], set()
    if not data.get("song") or not (src.parent / data["song"]).is_file():
        problems.append(f"The song file is missing: {data.get('song')}")
    parts = data.get("parts") or []
    if not parts:
        problems.append("No parts are listed. Name every part of the song and what it is made of.")
    for p in parts:
        name, role, layers = p.get("part", "?"), p.get("role"), p.get("layers") or []
        if role not in MAIN:
            problems.append(f"{name}: role must be one of {', '.join(MAIN)}.")
            continue
        if not layers:
            problems.append(f"{name}: no source is given.")
            continue
        for layer in layers:
            kind = layer.get("from")
            if kind not in SOURCES:
                problems.append(f"{name}: '{kind}' is not a known source. Use {', '.join(SOURCES)}.")
            elif (key := SOURCES[kind]) and not layer.get(key):
                problems.append(f"{name}: {kind} needs '{key}'.")
            elif kind == "one_shot":
                maker = layer.get("made_with")
                if maker not in MADE_WITH:
                    problems.append(f"{name}: say how {layer['file']} was made. made_with is one of {', '.join(MADE_WITH)}.")
                elif maker in ("licensed", "recorded"):
                    differs.append(f"{name} ({role}) uses {maker} one-shots instead of AI ones")
                makers.add(maker)
                length = seconds(src.parent / layer["file"])
                if not 0 < length <= MAX_ONE_SHOT:
                    problems.append(f"{name}: {layer['file']} " + (f"lasts {length:.1f} s, so it is a loop or a take, not a one-shot." if length else "cannot be read."))
        missing = MAIN[role] - {layer.get("from") for layer in layers}
        if missing:
            differs.append(f"{name} ({role}) has no {' or '.join(sorted(missing))} layer")
    absent = [r for r in ("drums", "melody") if parts and not any(p.get("role") in (r, "whole") for p in parts)]
    differs += [f"no {r} part is listed" for r in absent]
    differs = list(dict.fromkeys(differs))
    why = str(data.get("other_way") or "").strip()
    if differs and not why:
        problems.append("The song was not made the main way: " + "; ".join(differs) + ". Follow references/song-from-reference.md, section 3b, or use the next way listed there and say why in 'other_way', for example that this PC has no GPU for the model.")
    return {"passed": not problems, "problems": problems, "main_way": not differs, "one_shots": sorted(m for m in makers if m), **({"tell_the_owner": {"why": why, "differs": differs}} if differs and why else {})}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="kinearc song-check", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sources", help="song_sources.json")
    res = check(ap.parse_args(argv).sources)
    print(json.dumps(res, indent=1, ensure_ascii=False))
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
