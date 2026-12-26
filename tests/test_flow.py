import json
from pathlib import Path
import shutil
import subprocess

import pytest

MODULE = (Path(__file__).resolve().parents[1] / "assets" / "craft" / "kinearc-flow.js").as_uri()


def run(body: str):
    code = f"import * as m from {json.dumps(MODULE)};\n{body}"
    p = subprocess.run([shutil.which("node"), "--input-type=module", "-e", code], capture_output=True, text=True, timeout=30, check=False)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


@pytest.mark.parametrize("bounce", [0.03, 0.15, 0.5])
def test_a_spring_reaches_its_target_on_time_and_rests_there(bounce):
    hit, rest, peak = run(f"const f = (t) => m.spring(t, 0.4, {bounce}); console.log(JSON.stringify([f(0.4), f(4), Math.max(...Array.from({{length: 300}}, (_, i) => f(i / 100)))]));")
    assert hit == pytest.approx(1, abs=1e-6) and rest == pytest.approx(1, abs=1e-3)
    assert peak < 1 + bounce


def test_glide_never_jerks_when_a_new_target_comes_early():
    v = run("""
const f = (t) => m.glide(t, [[0, 0], [1, 100], [1.2, -50], [2, 300]]);
console.log(JSON.stringify(Array.from({length: 720}, (_, i) => f(i / 240))));""")
    speed = [(b - a) * 240 for a, b in zip(v, v[1:])]
    assert max(abs(b - a) for a, b in zip(speed, speed[1:])) < 0.1 * max(map(abs, speed))
    assert v[0] == 0 and v[-1] == pytest.approx(300, abs=3)


def test_groups_come_and_go_one_after_another():
    r = run("""
const a = [0, 1, 2].map((i) => m.arrive(1.02, {at: 1, i, gap: 0.05})), l = [0, 1, 2].map((i) => m.leave(1.2, {at: 1, i, gap: 0.05}));
console.log(JSON.stringify({a, l, before: m.leave(0.9, {at: 1}), after: m.leave(2, {at: 1})}));""")
    assert r["a"] == sorted(r["a"], reverse=True) and r["l"] == sorted(r["l"], reverse=True)
    assert r["before"] == 0 and r["after"] == pytest.approx(1.06)


def test_the_hero_lands_where_the_next_shot_wants_it():
    r = run("""
const p = [{at: 0, x: 100, y: 0, w: 50, h: 400, turn: 0}, {at: 1, x: 700, y: 300, w: 20, h: 90, turn: 1.57, bounce: 0.03}];
console.log(JSON.stringify([m.carry(0.8, p), m.carry(1, p), m.carry(3, p)]));""")
    moving, landed, rest = r
    assert moving["sx"] > 1.02 and moving["sx"] * moving["sy"] == pytest.approx(1)
    assert (landed["x"], landed["w"], landed["turn"]) == (pytest.approx(700, abs=0.01), pytest.approx(20, abs=0.01), pytest.approx(1.57, abs=0.001))
    assert rest["sx"] == pytest.approx(1, abs=1e-3)
