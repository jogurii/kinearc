import copy
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import animatic  # noqa: E402

SHOTS = [
    {"start": 0, "end": 1, "hero_as": "a dot", "action": "falls", "place": "page", "framing": "wide", "hero_size": 0.1, "cause": "opening",
     "sketch": {"ground": 0.9, "hero": {"shape": "round", "keys": [{"t": 0, "y": 0.1, "w": 0.1, "h": 0.1}, {"t": 0.5, "y": 0.4, "ease": "fall"}]}}},
    {"start": 1, "end": 2, "hero_as": "a door", "action": "opens", "place": "house", "framing": "close", "hero_size": 0.4, "cause": "the dot is pulled",
     "sketch": {"ground": 0.2, "hero": {"w": 0.4, "h": 0.9}, "world": [{"w": 0.8, "h": 1.2, "tone": 0.6}]}},
]  # fmt: skip


def codes(shots):
    return [i["code"] for i in animatic.check_sketches(shots)]


def test_sketch_problems_are_named():
    assert codes(SHOTS) == []
    bare = copy.deepcopy(SHOTS)
    del bare[1]["sketch"]
    assert codes(bare) == ["NO_SKETCH"]
    small = copy.deepcopy(SHOTS)
    small[1]["sketch"]["camera"] = [{"t": 1}, {"t": 1.5, "zoom": 0.2}]
    assert codes(small) == ["SIZE_CLAIM"]


def test_two_concepts_with_the_same_jobs_are_one_concept():
    other = {"shots": [{**s, "hero_as": j} for s, j in zip(SHOTS, ("a key", "a moon"))]}
    assert animatic.same_concepts({"a": {"shots": SHOTS}, "b": other}) == []
    assert len(animatic.same_concepts({"a": {"shots": SHOTS}, "b": {"shots": SHOTS}})) == 1


def test_keys_arrive_on_time_and_keep_what_they_leave_out():
    code = f"""import {{ at }} from {json.dumps((ROOT / 'assets/craft/kinearc-animatic.js').as_uri())};
const k = [{{t: 0, x: 0, w: 0.3}}, {{t: 2, x: 1, time: 0.5}}], b = {{x: 0.5, w: 0.2}};
console.log(JSON.stringify([at(k, 1.4, b), at(k, 1.75, b), at(k, 2, b)].map((p) => [p.x, p.w])));"""
    p = subprocess.run([shutil.which("node"), "--input-type=module", "-e", code], capture_output=True, text=True, timeout=30, check=False)
    assert p.returncode == 0, p.stderr
    before, middle, end = json.loads(p.stdout)
    assert before == [0, 0.3] and end == [1, 0.3]
    assert middle[0] == pytest.approx(0.5)


def test_a_concept_becomes_a_video(tmp_path, capsys):
    plan = tmp_path / "one.json"
    plan.write_text(json.dumps({"title": "One", "shots": SHOTS}), encoding="utf-8")
    code = animatic.main([str(plan), "--out_dir", str(tmp_path / "out"), "--size", "180x320", "--fps", "10"])
    result = json.loads(capsys.readouterr().out)
    assert code == 0, result
    assert (tmp_path / "out/one.mp4").stat().st_size > 1000
    assert (tmp_path / "out/one.png").exists() and "One" in (tmp_path / "out/compare.html").read_text(encoding="utf-8")
