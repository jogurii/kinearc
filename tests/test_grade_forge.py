import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest


REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
LOOKS_DIR = REPO_ROOT / "assets" / "looks"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import grade_forge  # noqa: E402

needs_ffmpeg = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="FFmpeg/FFprobe not on PATH"
)


def read_cube(path: Path) -> tuple[int, np.ndarray]:
    size = 0
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("LUT_3D_SIZE"):
            size = int(line.split()[1])
        elif line and (line[0].isdigit() or line[0] == "-"):
            rows.append([float(v) for v in line.split()])
    return size, np.array(rows)


def write_png(path: Path, rgb: np.ndarray) -> None:
    h, w, _ = rgb.shape
    subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
         "-i", "-", str(path)],
        input=rgb.astype(np.uint8).tobytes(), check=True)


def read_png(path: Path, w: int, h: int) -> np.ndarray:
    raw = subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(h, w, 3).astype(float)


def test_selftest_passes_through_cli() -> None:
    proc = subprocess.run(
        [sys.executable, "-B", str(SCRIPTS_DIR / "kinearc_cli.py"), "grade", "selftest"],
        capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout.strip().splitlines()[-1]) == {"selftest": "ok"}


def test_empty_look_bakes_identity_cube_in_red_fastest_order(tmp_path: Path) -> None:
    look = tmp_path / "plain.json"
    look.write_text(json.dumps({"name": "plain", "color": {}}), encoding="utf-8")
    cube, _ = grade_forge.build(look, n=5)
    size, table = read_cube(cube)
    assert size == 5 and table.shape == (125, 3)
    assert np.allclose(table, grade_forge.identity_grid(5), atol=1e-6)
    assert np.allclose(table[1], [0.25, 0, 0]) and np.allclose(table[5], [0, 0.25, 0])


def test_color_controls_move_pixels_the_right_way() -> None:
    gray = np.array([[0.5, 0.5, 0.5]])
    warm = grade_forge.apply_color(gray, {"temperature": 0.6})[0]
    cool = grade_forge.apply_color(gray, {"temperature": -0.6})[0]
    assert warm[0] > warm[2] and cool[2] > cool[0]

    red = np.array([[0.8, 0.2, 0.2]])
    mono = grade_forge.apply_color(red, {"saturation": 0.0})[0]
    assert np.ptp(mono) < 1e-9

    ramp = np.linspace(0, 1, 11)[:, None].repeat(3, 1)
    punchy = grade_forge.apply_color(ramp, {"contrast": 1.5, "pivot": 0.45})
    assert np.allclose(punchy[[0, -1]], ramp[[0, -1]]), "S-curve keeps black and white fixed"
    assert punchy[2, 0] < ramp[2, 0] and punchy[8, 0] > ramp[8, 0]

    faded = grade_forge.apply_color(np.zeros((1, 3)), {"fade": 0.06})[0]
    assert np.allclose(faded, 0.06)


def test_split_toning_shifts_hue_without_changing_luma() -> None:
    mid = np.array([[0.3, 0.3, 0.3], [0.7, 0.7, 0.7]])
    split = {"shadows": [0.1, 0.4, 0.5], "highlights": [1.0, 0.7, 0.4], "amount": 0.3}
    out = grade_forge.apply_color(mid, {"split": split})
    assert np.allclose(out @ grade_forge.LUMA, mid @ grade_forge.LUMA, atol=1e-9)
    assert out[0, 2] > out[0, 0] and out[1, 0] > out[1, 2]


@pytest.mark.parametrize("name", ["netral", "kabut-dingin", "bleach-bypass", "film-hangat"])
def test_bundled_cube_matches_its_json(tmp_path: Path, name: str) -> None:
    src = LOOKS_DIR / f"{name}.json"
    look = json.loads(src.read_text(encoding="utf-8"))
    assert "color" in look and "optics" in look
    shutil.copy(src, tmp_path / src.name)
    fresh, _ = grade_forge.build(tmp_path / src.name)
    size_a, committed = read_cube(LOOKS_DIR / f"{name}.cube")
    size_b, rebuilt = read_cube(fresh)
    assert size_a == size_b == 33
    assert np.allclose(committed, rebuilt, atol=2e-6), f"{name}.cube is stale: run `grade build`"


def test_build_keeps_match_lut_and_refuses_missing_one(tmp_path: Path) -> None:
    cube = tmp_path / "m.cube"
    cube.write_text("LUT_3D_SIZE 2\nkeep\n", encoding="utf-8")
    (tmp_path / "m.json").write_text(json.dumps({"name": "m", "source": "match"}), encoding="utf-8")
    grade_forge.build(tmp_path / "m.json")
    assert "keep" in cube.read_text(encoding="utf-8")

    (tmp_path / "orphan.json").write_text(json.dumps({"name": "orphan"}), encoding="utf-8")
    with pytest.raises(FileNotFoundError):
        grade_forge.build(tmp_path / "orphan.json")


@needs_ffmpeg
def test_ffmpeg_apply_matches_numpy_pipeline(tmp_path: Path) -> None:
    rng = np.random.default_rng(3)
    img = rng.integers(0, 256, size=(48, 64, 3))
    src = tmp_path / "in.png"
    write_png(src, img)
    look = tmp_path / "look.json"
    shutil.copy(LOOKS_DIR / "film-hangat.json", look)
    out = tmp_path / "out.png"
    grade_forge.apply(look, src, out, optics=False, interp="trilinear")
    got = read_png(out, 64, 48)
    color = json.loads(look.read_text(encoding="utf-8"))["color"]
    want = grade_forge.apply_color(img.reshape(-1, 3) / 255.0, color).reshape(48, 64, 3) * 255
    assert np.abs(got - want).mean() < 1.5
    assert np.abs(got - img).mean() > 5, "the look must visibly change the image"


@needs_ffmpeg
def test_match_moves_source_toward_reference(tmp_path: Path) -> None:
    def clip(path: Path, c0: str, c1: str) -> None:
        subprocess.run(
            ["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi",
             "-i", f"gradients=s=160x90:c0={c0}:c1={c1}:d=1:r=10:speed=0",
             "-pix_fmt", "yuv420p", str(path)],
            check=True)

    ref, src = tmp_path / "ref.mp4", tmp_path / "src.mp4"
    clip(ref, "0x0c1a2e", "0x3d6a9a")
    clip(src, "0x6b5a40", "0xd8c8a8")
    (tmp_path / "looks").mkdir()
    stats = grade_forge.match(ref, src, tmp_path / "looks" / "match", strength=0.8, n=17)
    assert set(stats) >= {"ref_mean_lab", "src_mean_lab"}
    out = tmp_path / "matched.mp4"
    grade_forge.apply(tmp_path / "looks" / "match.json", src, out, optics=False)
    before = grade_forge.lab_stats(src)["mean"]
    after = grade_forge.lab_stats(out)["mean"]
    goal = grade_forge.lab_stats(ref)["mean"]
    dist = lambda a, b: float(np.linalg.norm(np.subtract(a, b)))  # noqa: E731
    assert dist(after, goal) < 0.5 * dist(before, goal)


def test_cli_stills_passes_width_and_height(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import kinearc_cli

    scene = tmp_path / "scene.html"
    scene.write_text("<html></html>", encoding="utf-8")
    seen: list[list[str]] = []
    monkeypatch.setattr(kinearc_cli, "_require_engine_and_node", lambda: "node")
    monkeypatch.setattr(kinearc_cli, "_run_streaming_node", lambda cmd, env, stream_stdout=False: seen.append(cmd) or 0)

    base = dict(scene=str(scene), out_dir=str(tmp_path / "out"), times="1.0", scale=1.0)
    assert kinearc_cli.cmd_stills(argparse.Namespace(**base, width=1080, height=1920)) == 0
    assert kinearc_cli.cmd_stills(argparse.Namespace(**base, width=None, height=None)) == 0
    vertical, default = seen
    assert vertical[vertical.index("--width") + 1] == "1080" and vertical[vertical.index("--height") + 1] == "1920"
    assert "--width" not in default and "--height" not in default


def test_grading_is_documented_and_routed() -> None:
    skill = (REPO_ROOT / "SKILL.md").read_text(encoding="utf-8") + (REPO_ROOT / "references" / "index.md").read_text(encoding="utf-8")
    assert "references/grading.md" in skill and "kinearc-grade.js" in skill
    guide = (REPO_ROOT / "references" / "grading.md").read_text(encoding="utf-8")
    for token in ("grade build", "grade apply", "grade match", "createFinishPass", "setLook", "lut3d"):
        assert token in guide
    js = (REPO_ROOT / "assets" / "craft" / "kinearc-grade.js").read_text(encoding="utf-8")
    assert "export function createFinishPass" in js and "export async function loadCube" in js
