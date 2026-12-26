#!/usr/bin/env python3
"""
project_check.py - Run the final checks that belong to a project's workflow, in one command.

    kinearc check final.mp4 --manifest design-manifest.json [inputs]
    kinearc check final.mp4 --workflow music-led --hits out/song/hits.json --cues out/sfx/cues.json --loop

Inputs a check needs: --timeline (pacing), --script and --lang (speech), --cues (effects), --hits (beats), --shots (storyboard), --song-sources (song),
--notes mine.json ref.json (song overlap), --reference ref.mp4 (clone).
--previous old.mp4 --expect 3-5.5,8-9 works in every workflow: it fails when anything outside those seconds changed.
A check without its input is listed under "not_checked", never counted as passed.
The song is the exception: a music-led piece checked with --hits fails without --song-sources.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import subprocess
import sys

from beat_sync import MIN_HITS, MIN_MATCH
from manifest_forge import WORKFLOWS, workflow_of

CLI = Path(__file__).with_name("kinearc_cli.py")


def run(args: list[str]) -> tuple[int, str]:
    p = subprocess.run([sys.executable, "-B", str(CLI), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, p.stdout if p.returncode == 0 or p.stdout.strip() else p.stderr


def parse(text: str) -> dict:
    start = text.find("{")
    if start < 0:
        raise RuntimeError(text.strip()[-300:] or "The check printed nothing.")
    return json.JSONDecoder().raw_decode(text[start:])[0]


def file_check(video: str, manifest: dict) -> dict:
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,r_frame_rate:format=duration", "-of", "json", video], capture_output=True, text=True, encoding="utf-8")
    info = json.loads(probe.stdout or "{}")
    if not info.get("streams"):
        raise RuntimeError(f"Cannot read {video}")
    pic = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    sound = any(s["codec_type"] == "audio" for s in info["streams"])
    problems = []
    if pic is None:
        raise RuntimeError(f"No picture in {video}")
    num, den = (int(v) for v in pic["r_frame_rate"].split("/"))
    fmt = manifest.get("format") or {}
    scale = fmt.get("scale") or 1
    if fmt and (pic["width"], pic["height"]) != (fmt["width"] * scale, fmt["height"] * scale):
        problems.append(f"Size is {pic['width']}x{pic['height']}, the manifest says {fmt['width'] * scale}x{fmt['height'] * scale}.")
    if fmt.get("fps") and abs(num / den - fmt["fps"]) > 0.1:
        problems.append(f"Frame rate is {num / den:.2f}, the manifest says {fmt['fps']}.")
    res = {"size": f"{pic['width']}x{pic['height']}", "fps": round(num / den, 2), "seconds": round(float(info["format"]["duration"]), 2)}
    if not sound:
        problems.append("There is no sound.")
    else:
        log = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", video, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
        tail = log[log.rfind("Summary:") :]
        lufs, peak = (re.search(p, tail) for p in (r"I:\s+(-?[\d.]+|-inf)", r"Peak:\s+(-?[\d.]+|-inf)"))
        if not (lufs and peak):
            raise RuntimeError("FFmpeg could not measure the loudness.")
        res["lufs"], res["true_peak_db"] = float(lufs[1]), float(peak[1])
        target = float((manifest.get("audio") or {}).get("target_lufs", -14.0))
        if abs(res["lufs"] - target) > 1.5:
            problems.append(f"Loudness is {res['lufs']} LUFS, the target is {target}.")
        if res["true_peak_db"] > -1.0:
            problems.append(f"True peak is {res['true_peak_db']} dB, the limit is -1.")
    return {"passed": not problems, "problems": problems, **res}


def beat_check(a: argparse.Namespace, out: Path) -> dict:
    r = parse(run(["beat-sync", a.video, "--hits", a.hits, "--out_dir", str(out)])[1])
    problems = []
    o = r["overall"]
    if o["checked"] >= MIN_HITS and o["match"] < MIN_MATCH:
        weak = sorted({t for v in r["groups"].values() for t in v["weak"]})
        problems.append(f"The picture does not follow the music: match {o['match']}, chance is 0.5 and {MIN_MATCH} is the least. Weakest hits: {weak[:10]}")
    if a.loop and r["loop_seam"] > max(1.0, r["typical_change"]):
        problems.append(f"The loop jumps: last to first frame changes {r['loop_seam']}, a normal frame {r['typical_change']}.")
    return {"passed": not problems, "problems": problems, "match": o["match"], "weak": {g: len(v["weak"]) for g, v in r["groups"].items()}, "loop_seam": r["loop_seam"], "typical_change": r["typical_change"]}


def audit_check(a: argparse.Namespace, manifest: dict) -> dict:
    mode = manifest.get("pacing_mode") or WORKFLOWS[a.workflow]["pacing"]
    r = parse(run(["audit", "--timeline", a.timeline, "--profile", mode])[1])
    return {"passed": r["passed"], "problems": [i["message"] for i in r["issues"]], "score": r["score"]}


def speech_check(a: argparse.Namespace) -> dict:
    r = parse(run(["speech-check", "--video", a.video, "--script", a.script, "--lang", a.lang])[1])
    return {"passed": r["ok"], "problems": [] if r["ok"] else [json.dumps(g, ensure_ascii=False) for g in r["gaps"]], "matched": r["matched"]}


def sfx_check(a: argparse.Namespace) -> dict:
    r = parse(run(["sfx", "check", a.cues])[1])
    return {"passed": r["passed"], "problems": [f"{i['file']} {i['message']}".strip() for i in r["issues"]], "source_known": f"{r['source_known']} of {r['files']} files", "balance_measured": r["balance_measured"]}


def storyboard_check(a: argparse.Namespace, out: Path) -> dict:
    r = parse(run(["shots", a.shots, "--video", a.video, "--out_dir", str(out)])[1])
    return {"passed": r["passed"], "problems": [i["message"] for i in r["issues"]], "shots": r["shots"], "sheet": r.get("sheet")}


def song_check(a: argparse.Namespace) -> dict:
    if not a.song_sources:
        return {"passed": False, "problems": ["Nobody wrote down what the song is made of. Write song_sources.json and give it as --song-sources."]}
    return parse(run(["song-check", a.song_sources])[1])


def overlap_check(a: argparse.Namespace) -> dict:
    code, text = run(["ear", "overlap", a.notes[1], a.notes[0]])
    return {"passed": code == 0, "problems": [] if code == 0 else ["The song's notes are too close to the reference."], **parse(text)}


def clone_check(a: argparse.Namespace, out: Path) -> dict:
    r = parse(run(["micro-audit", a.reference, a.video, "--out_dir", str(out / "clone")])[1])
    n = {k: v["count"] for k, v in r["totals"].items()}
    problems = [] if r["frames_ref"] == r["frames_clone"] else [f"Length differs: {r['frames_ref']} and {r['frames_clone']} frames."]
    if sum(n.values()):
        problems.append(f"{sum(n.values())} small differences left. Look at {out / 'clone' / 'micro_audit.png'}; compression noise is part of them.")
    return {"passed": not problems, "problems": problems, "differences": n}


def change_check(a: argparse.Namespace, out: Path) -> dict:
    args = ["micro-audit", a.previous, a.video, "--out_dir", str(out / "changes"), "--top", "24"]
    code, text = run(args + (["--expect", a.expect] if a.expect else []))
    r = parse(text)
    bad = r.get("unexpected_seconds", [])
    return {"passed": code == 0, "problems": [f"Changed outside the expected part: {bad}"] if bad else ([] if code == 0 else [text[-200:]]), "changed_seconds": r["changed_seconds"]}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="kinearc check", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--manifest", help="design-manifest.json; sets the workflow, size and loudness target")
    ap.add_argument("--workflow", choices=WORKFLOWS)
    ap.add_argument("--timeline")
    ap.add_argument("--script")
    ap.add_argument("--lang", default="en")
    ap.add_argument("--cues")
    ap.add_argument("--hits")
    ap.add_argument("--shots", help="shot_plan.json of the approved storyboard")
    ap.add_argument("--song-sources", help="song_sources.json: what every part of the song is made of")
    ap.add_argument("--loop", action="store_true", help="The piece is meant to loop")
    ap.add_argument("--notes", nargs=2, metavar=("MINE", "REFERENCE"))
    ap.add_argument("--reference")
    ap.add_argument("--previous")
    ap.add_argument("--expect", help="Seconds that were meant to change, such as 3-5.5,8-9")
    ap.add_argument("--out_dir", default=".kinearc_analysis")
    a = ap.parse_args(argv)
    manifest = json.loads(Path(a.manifest).read_text(encoding="utf-8-sig")) if a.manifest else {}
    a.workflow = a.workflow or (workflow_of(manifest) if manifest else None)
    if not a.workflow:
        ap.error("give --manifest or --workflow")
    if a.expect and not a.previous:
        ap.error("--expect needs --previous")
    out = Path(a.out_dir)
    known = {
        "file": (True, lambda: file_check(a.video, manifest)),
        "pacing": (a.timeline, lambda: audit_check(a, manifest)),
        "speech": (a.script, lambda: speech_check(a)),
        "effects": (a.cues, lambda: sfx_check(a)),
        "storyboard": (a.shots, lambda: storyboard_check(a, out)),
        "song": (a.song_sources or (a.workflow == "music-led" and a.hits), lambda: song_check(a)),
        "beats": (a.hits, lambda: beat_check(a, out)),
        "song_overlap": (a.notes, lambda: overlap_check(a)),
        "clone": (a.reference, lambda: clone_check(a, out)),
        "changes": (a.previous, lambda: change_check(a, out)),
    }
    needs = {"pacing": "--timeline", "speech": "--script", "effects": "--cues", "storyboard": "--shots", "song": "--song-sources", "beats": "--hits", "song_overlap": "--notes", "clone": "--reference"}
    wanted = WORKFLOWS[a.workflow]["checks"]
    todo = [k for k, (given, _) in known.items() if given]

    def safe(k: str) -> dict:
        try:
            return known[k][1]()
        except (RuntimeError, ValueError, KeyError, OSError) as e:
            return {"passed": False, "problems": [f"The check could not run: {e}"]}

    heavy = [k for k in todo if k in ("clone", "changes")]
    light = [k for k in todo if k not in heavy]
    with ThreadPoolExecutor(3) as pool:
        results = dict(zip(light, pool.map(safe, light)))
    for k in heavy:
        results[k] = safe(k)
    res = {"workflow": a.workflow, "passed": all(r["passed"] for r in results.values()), "checks": results, "not_checked": {k: f"needs {needs[k]}" for k in wanted if k not in results}}
    if "balance_measured" in results.get("effects", {}) and not results["effects"]["balance_measured"]:
        res["not_checked"]["effects_balance"] = "needs cues_balanced.json from sfx-balance as --cues"
    out.mkdir(parents=True, exist_ok=True)
    (out / "check.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(res, indent=1, ensure_ascii=False))
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
