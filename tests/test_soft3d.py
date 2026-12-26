import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

import cv2
import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
CODE = ROOT / "assets" / "craft" / "kinearc-soft3d.js"


def node(body: str):
    code = f"import * as m from {json.dumps(CODE.as_uri())};\n{body}"
    return subprocess.run([shutil.which("node"), "--input-type=module", "-e", code], capture_output=True, text=True, timeout=30, check=False)


def test_keys_wait_move_and_land_exactly():
    p = node("console.log(JSON.stringify([0, 1, 1.5, 2, 5].map((t) => m.keys(t, [0, 4], [1, 2, [10, 0]], [3, 4, [20, 0], 'fall']))));")
    assert json.loads(p.stdout) == [[0, 4], [0, 4], [5, 2], [10, 0], [20, 0]]


def test_unknown_ease_is_refused():
    p = node("m.keys(2, 0, [1, 3, 1, 'bouncy']);")
    assert p.returncode != 0 and "Unknown ease" in p.stderr


def test_ring_starts_after_the_hit_and_hop_lands_on_it():
    p = node("console.log(JSON.stringify([m.ring(1, 1), m.ring(1.03, 1), Math.abs(m.ring(3, 1)) < 1e-4, m.hop(0.9, 1), m.hop(1, 1), m.hop(0.7, 1)]));")
    before, strong, faded, top, landed, early = json.loads(p.stdout)
    assert before == 0 and strong > 0.5 and faded and top == pytest.approx(1) and landed == 0 and early == 0


def stills(folder: Path, page: str, times: str):
    shutil.copy(CODE, folder / CODE.name)
    (folder / "scene.html").write_text(page, encoding="utf-8")
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "kinearc_cli.py"), "stills", "--scene", str(folder / "scene.html"), "--out_dir", str(folder / "out"),
                           "--width", "180", "--height", "320", "--times", times], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=100, check=False)


def guide_page():
    page = re.search(r"```html\n(.*?)```", (ROOT / "references" / "soft-3d.md").read_text(encoding="utf-8"), re.S).group(1)
    return page.replace('width="1080" height="1920"', 'width="180" height="320"')


def test_the_scene_in_the_guide_renders_and_melts(tmp_path):
    p = stills(tmp_path, guide_page(), "0,1.9")
    pictures = [cv2.imread(str(f)).astype(int) for f in sorted((tmp_path / "out").glob("*.png"))]
    assert len(pictures) == 2, p.stdout + p.stderr
    blue, _, red = np.moveaxis(pictures[0], 2, 0)
    assert (red - blue > 80).any() and (blue - red > 80).any()
    assert np.abs(pictures[0] - pictures[1]).mean() > 3


def test_a_missing_value_is_named(tmp_path):
    p = stills(tmp_path, guide_page().replace("stretch: keys(", "strech: keys("), "0")
    assert p.returncode != 0 and 'for "stretch"' in p.stdout + p.stderr
