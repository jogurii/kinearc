import json
from pathlib import Path
import shutil
import subprocess

import pytest

MODULE = (Path(__file__).resolve().parents[1] / "assets" / "craft" / "kinearc-dots.js").as_uri()


def node(body: str):
    code = f"import * as m from {json.dumps(MODULE)};\n{body}"
    return subprocess.run([shutil.which("node"), "--input-type=module", "-e", code], capture_output=True, text=True, timeout=30, check=False)


def run(body: str):
    p = node(body)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


def test_pairing_keeps_the_order_and_uses_every_target():
    r = run("""
const from = [90, 10, 50, 70, 30].map((x) => [x, 0, 1, 0]), to = [[300, 5, 1, 0], [100, 5, 1, 0], [200, 5, 1, 0]];
console.log(JSON.stringify(m.pairDots(from, to).map((d) => d[0])));""")
    assert r == [300, 100, 200, 200, 100]


def test_too_many_targets_are_refused():
    p = node("m.pairDots([[0, 0, 1, 0]], [[1, 1, 1, 0], [2, 2, 1, 0]]);")
    assert p.returncode != 0 and "Start from the fullest picture" in p.stderr


def test_a_dot_waits_travels_and_lands_exactly():
    r = run("""
const legs = [[1, 2, [100, 0, 4], 40], [3, 4, [100, 300, 2]]], at = (t) => { const o = [0, 0, 0], s = m.dotAt([0, 0, 4], legs, t, o); return [s, ...o]; };
console.log(JSON.stringify([0.5, 1.5, 2, 2.5, 9].map(at)));""")
    assert r[0] == [0, 0, 0, 4] and r[2] == r[3] == [1, 100, 0, 4] and r[4] == [2, 100, 300, 2]
    stage, x, y, radius = r[1]
    assert (stage, x, y, radius) == (0.5, pytest.approx(50), pytest.approx(20), pytest.approx(2))
