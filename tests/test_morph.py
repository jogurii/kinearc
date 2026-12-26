import json
from pathlib import Path
import shutil
import subprocess

import pytest

MODULE = (Path(__file__).resolve().parents[1] / "assets" / "craft" / "kinearc-morph.js").as_uri()


def run(body: str) -> dict:
    code = f"import * as m from {json.dumps(MODULE)};\n{body}"
    p = subprocess.run([shutil.which("node"), "--input-type=module", "-e", code], capture_output=True, text=True, timeout=30, check=False)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


def test_slot_touches_on_the_hit_and_settles_in_place():
    r = run("""
const o = {hit: 1.75, from: [300, -200, 90], slot: [540, 960, 120]};
const at = (t) => m.slotIn(t, o);
console.log(JSON.stringify({before: at(1.7), hit: at(1.75), pushed: at(1.8), rest: at(4), start: at(0)}));""")
    assert r["before"]["y"] < 930 and not r["before"]["landed"]
    assert r["hit"]["landed"] and r["hit"]["x"] == 540 and r["hit"]["y"] == pytest.approx(960, abs=1)
    assert r["pushed"]["push"] > 5 and r["pushed"]["rx"] > r["pushed"]["ry"]
    assert r["rest"]["rx"] == pytest.approx(120, abs=0.1) and r["rest"]["push"] == pytest.approx(0, abs=0.1)
    assert r["start"]["y"] == -200


def test_world_changes_on_the_hit_and_not_a_frame_early():
    r = run("""
const h = [3, 3.625, 4]; const f = (t) => m.worldSwap(t, h);
console.log(JSON.stringify([f(2.99), f(3), f(3.6249), f(3.625), f(9)]));""")
    assert [w["index"] for w in r] == [-1, 0, 0, 1, 2]
    assert r[0]["beat"] == 0 and r[1]["beat"] > 0.1 and r[4]["enter"] == 1


def test_scale_keeps_the_hero_where_it_is_pinned():
    r = run("""
const o = {start: 2, hit: 3, focus: [700, 400], pin: [540, 960], zoomFrom: 6, zoomTo: 0.8};
console.log(JSON.stringify([1.5, 2.3, 2.5, 2.8, 3, 5].map((t) => { const c = m.scaleReveal(t, o); return [c.zoom, 700 * c.zoom + c.x, 400 * c.zoom + c.y]; })));""")
    assert r[0][0] == pytest.approx(6) and r[-1][0] == pytest.approx(0.8) and r[4][0] == pytest.approx(0.8)
    for _, x, y in r:
        assert (x, y) == (pytest.approx(540), pytest.approx(960))
    assert [z for z, _, _ in r] == sorted((z for z, _, _ in r), reverse=True)


def test_stretch_keeps_its_area():
    r = run("""
const o = {start: 5, hit: 5.3, r: 130, length: 760};
console.log(JSON.stringify([4, 5.1, 5.2, 5.3, 5.36, 7].map((t) => m.stretch(t, o))));""")
    for s in r:
        area = s["thickness"] * 2 * s["half"] + 3.14159265 * s["thickness"] ** 2 / 4
        assert area == pytest.approx(3.14159265 * 130**2, rel=0.001)
    assert r[0]["half"] == pytest.approx(0, abs=0.01)
    assert 2 * r[3]["half"] + r[3]["thickness"] == pytest.approx(760, rel=0.001)


@pytest.mark.parametrize("at", [(540, 960), (100, 1800)])
def test_flood_covers_every_corner(at):
    r = run(f"""
const o = {{hit: 7, from: [{at[0]}, {at[1]}, 90], width: 1080, height: 1920}};
const f = (t) => m.flood(t, o); const e = f(7.3);
console.log(JSON.stringify({{before: f(6.9), end: e, short: [[0,0],[1080,0],[0,1920],[1080,1920]].filter(([x,y]) => Math.hypot(x-e.x, y-e.y) > e.r).length}}));""")
    assert r["before"]["r"] == 90 and not r["before"]["covered"]
    assert r["end"]["covered"] and r["short"] == 0


def test_example_uses_the_current_module():
    root = Path(__file__).resolve().parents[1]
    assert (root / "examples/hero-morphs/scenes/kinearc-morph.js").read_text(encoding="utf-8") == (root / "assets/craft/kinearc-morph.js").read_text(encoding="utf-8")
