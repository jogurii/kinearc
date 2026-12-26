#!/usr/bin/env python3
"""
animatic.py - Turn storyboards into rough moving versions, so weak concepts are dropped before anything is drawn.

    kinearc animatic a.json b.json c.json --song song.wav --out_dir out/animatic

Each file is a shot_plan.json whose shots also carry a "sketch": plain grey shapes, one coloured hero and a camera
(references/animatic.md). Writes <name>.mp4 for every concept, a sheet with one frame per shot, and compare.html to
watch them next to each other. Every concept goes through `kinearc shots`, the claimed hero_size is compared with the
drawn one, and concepts that give the hero the same jobs are reported as one concept.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import html
import json
from pathlib import Path
import shutil
import subprocess
import sys

import shot_check

ROOT = Path(__file__).resolve().parents[1]
PLAYER = ROOT / "assets" / "craft" / "kinearc-animatic.js"
SCENE = """<!doctype html><meta charset="utf-8"><style>html,body{{margin:0}}canvas{{display:block}}</style>
<canvas id="c" width="{w}" height="{h}"></canvas>
<script>window.ready = new Promise((r) => {{ window.__resolveReady = r; }});</script>
<script type="module">
import {{ drawAnimatic }} from "./kinearc-animatic.js";
const plan = await (await fetch("./plan.json")).json();
const g = document.getElementById("c").getContext("2d");
window.kinearc = {{ totalDuration: {end}, ready: window.ready, seek: (t) => drawAnimatic(g, plan, t, {w}, {h}) }};
window.kinearc.seek(0);
window.__resolveReady();
</script>
"""


def drawn_size(sketch: dict) -> float:
    """Thinner side of the hero at the end of the shot, as a share of the short side."""
    size = {"w": 0.2, "h": 0.2}
    for key in sketch["hero"].get("keys") or [sketch["hero"]]:
        size.update({k: key[k] for k in ("w", "h") if k in key})
    zoom = 1.0
    for key in sketch.get("camera") or []:
        zoom = key.get("zoom", zoom)
    return min(1.0, min(size.values()) * zoom)


def check_sketches(shots: list[dict]) -> list[dict]:
    out = []
    for n, s in enumerate(shots, 1):
        sketch = s.get("sketch") or {}
        if "hero" not in sketch or "ground" not in sketch:
            out.append({"code": "NO_SKETCH", "message": f"Shot {n} needs a sketch with at least ground and hero."})
            continue
        real, claim = drawn_size(sketch), s.get("hero_size")
        if claim is not None and not real / 1.6 <= float(claim) <= real * 1.6:
            out.append({"code": "SIZE_CLAIM", "message": f"Shot {n} says hero_size {claim}, but the sketch ends at {real:.2f}."})
    return out


def same_concepts(plans: dict[str, dict]) -> list[str]:
    jobs = {n: {shot_check._key(s.get("hero_as", "")) for s in p["shots"]} for n, p in plans.items()}
    names = list(jobs)
    return [
        f"{a} and {b} give the hero mostly the same jobs. Replace one with a different idea."
        for i, a in enumerate(names)
        for b in names[i + 1 :]
        if len(jobs[a] & jobs[b]) * 2 > min(len(jobs[a]), len(jobs[b]))
    ]


def run(cmd: list[str]) -> None:
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    if p.returncode:
        raise RuntimeError((p.stderr or p.stdout).strip()[-600:])


def render(name: str, plan: dict, song: str | None, out: Path, size: tuple[int, int], fps: int) -> Path:
    work = out / name
    work.mkdir(parents=True, exist_ok=True)
    end = float(plan["shots"][-1]["end"])
    shutil.copyfile(PLAYER, work / PLAYER.name)
    (work / "plan.json").write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    (work / "scene.html").write_text(SCENE.format(w=size[0], h=size[1], end=end), encoding="utf-8")
    project = {"fps": fps, "width": size[0], "height": size[1], "scenes": [{"path": "scene.html", "duration": end}]}
    (work / "kinearc.project.json").write_text(json.dumps(project), encoding="utf-8")
    silent, final = work / "silent.mp4", out / f"{name}.mp4"
    run([sys.executable, str(ROOT / "scripts" / "kinearc_cli.py"), "render", "--project", str(work / "kinearc.project.json"), "--out", str(silent), "--no-workflow", "animatic"])
    if song:
        run(["ffmpeg", "-v", "error", "-y", "-i", str(silent), "-i", song, "-map", "0:v", "-map", "1:a", "-t", str(end), "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", str(final)])
    else:
        shutil.copyfile(silent, final)
    return final


def write_page(path: Path, plans: dict[str, dict]) -> None:
    cards = "".join(
        f'<article><h2>{html.escape(p.get("title", n))}</h2><video src="{html.escape(n)}.mp4" controls playsinline preload="auto"></video><p>{html.escape(p.get("idea", ""))}</p></article>'
        for n, p in plans.items()
    )
    path.write_text(
        '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Animatic</title>'
        "<style>body{margin:24px;font:16px/1.5 system-ui;background:#1b1c1f;color:#eee}main{display:flex;flex-wrap:wrap;gap:28px}"
        "article{flex:1 1 240px;max-width:340px}h2{font-size:18px;margin:0 0 8px}video{width:100%;display:block}p{color:#c9c9cc}</style>"
        f"<main>{cards}</main><script>const v=[...document.querySelectorAll('video')];"
        "v.forEach(a=>a.onplay=()=>v.forEach(b=>b!==a&&b.pause()))</script>",
        encoding="utf-8",
    )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="kinearc animatic", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plans", nargs="+", help="shot_plan.json files with sketches, one per concept")
    ap.add_argument("--song", help="Song or click track laid under every concept")
    ap.add_argument("--out_dir", default="out/animatic")
    ap.add_argument("--size", default="540x960", help="Frame size, default 540x960")
    ap.add_argument("--fps", type=int, default=30)
    a = ap.parse_args(argv)
    plans = {Path(p).stem: json.loads(Path(p).read_text(encoding="utf-8-sig")) for p in a.plans}
    if len(plans) != len(a.plans):
        ap.error("Every plan needs its own file name.")
    size = tuple(int(v) for v in a.size.split("x"))
    out = Path(a.out_dir)
    issues = {n: shot_check.check_plan(p["shots"]) + check_sketches(p["shots"]) for n, p in plans.items()}
    broken = {n for n, found in issues.items() if any(i["code"] in ("NO_SKETCH", "MISSING") for i in found)}
    ready = {n: p for n, p in plans.items() if n not in broken}
    out.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(3) as pool:
        videos = dict(zip(ready, pool.map(lambda n: render(n, ready[n], a.song, out, size, a.fps), ready)))
    for n, video in videos.items():
        frames = shot_check.read_shots(str(video), ready[n]["shots"])
        issues[n] += [{"code": "SAME_PICTURE", "message": f"Shots {k} and {k + 1} look the same on screen."} for k in shot_check.same_pictures(frames)]
        shot_check.write_sheet(out / f"{n}.png", frames)
    if ready:
        write_page(out / "compare.html", ready)
    alike = same_concepts(plans)
    ok = not alike and not any(issues.values())
    print(json.dumps({"passed": ok, "page": str(out / "compare.html") if ready else None, "same_concepts": alike, "concepts": issues}, indent=1, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
