import json
from pathlib import Path
import subprocess
import sys

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import kinearc_cli  # noqa: E402
import project_check  # noqa: E402
import shot_check  # noqa: E402

GOOD = [
    {"start": 0, "end": 1, "hero_as": "the dot of the i", "action": "drops onto the stem", "place": "page", "framing": "wide", "hero_size": 0.07, "cause": "opening"},
    {"start": 1, "end": 2, "hero_as": "a sun", "action": "rises", "place": "sea", "framing": "wide", "hero_size": 0.3, "cause": "the page tips over"},
    {"start": 2, "end": 3, "hero_as": "a ball", "action": "is kicked", "place": "court", "framing": "low", "hero_size": 0.12, "cause": "the sun falls"},
    {"start": 3, "end": 4, "hero_as": "a cursor", "action": "presses send", "place": "phone", "framing": "close", "hero_size": 0.1, "cause": "the ball hits the lens"},
]


def codes(shots: list[dict]) -> set[str]:
    return {i["code"] for i in shot_check.check_plan(shots)}


def changed(**by_shot) -> list[dict]:
    return [{**s, **{k: v[i] for k, v in by_shot.items()}} for i, s in enumerate(GOOD)]


def test_a_varied_plan_passes():
    assert codes(GOOD) == set()


@pytest.mark.parametrize(
    ("shots", "code"),
    [
        (changed(hero_as=["a bar"] * 4), "HERO_UNCHANGED"),
        (changed(hero_as=["a bar", "a bar", "A  bar", "a line"]), "HERO_UNCHANGED"),
        (changed(place=["page", "page", "court", "phone"], hero_as=["a dot", "a dot", "a ball", "a cursor"]), "SAME_FRAMING"),
        (changed(hero_size=[0.05, 0.014, 0.014, 0.05]), "HERO_THIN"),
        (changed(hero_size=[0.1, 0.11, 0.12, 0.1]), "ONE_SIZE"),
        (changed(cause=["opening", " ", "b", "c"]), "MISSING"),
        (changed(start=[0, 1.5, 2, 3]), "GAP"),
    ],
)
def test_each_fault_is_named(shots, code):
    assert code in codes(shots)


def test_one_framing_may_stay_while_the_hero_changes_its_job():
    assert codes(changed(place=["page"] * 4, framing=["wide"] * 4)) == set()


def test_a_thin_hero_is_fine_for_a_moment():
    shots = changed(start=[0, 1, 1.4, 3], end=[1, 1.4, 3, 4], hero_size=[0.07, 0.014, 0.12, 0.1])
    assert codes(shots) == set()


def test_a_size_that_is_not_a_share_is_refused():
    with pytest.raises(ValueError, match="between 0 and 1"):
        shot_check.check_plan(changed(hero_size=[70, 0.3, 0.12, 0.1]))


@pytest.fixture(scope="module")
def video(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Shots 2 and 3 are one picture with a small moving part; 1 and 4 differ only in shape, on the same ground."""
    p = tmp_path_factory.mktemp("shots") / "v.mp4"
    box = "drawbox={}:t=fill:enable='between(t,{},{})'"
    f = ",".join([
        box.format("80:40:30:30:red", 0, 0.99),
        box.format("40:200:140:120:black", 1, 2.99),
        box.format("60:100:6:40:black", 1, 1.99),
        box.format("150:100:6:40:black", 2, 2.99),
        box.format("20:330:180:12:black", 3, 4),
    ])
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i", "color=white:s=216x384:r=30:d=4", "-f", "lavfi", "-i", "sine=f=300:d=4", "-vf", f, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(p)], check=True)
    return p


def test_a_claimed_change_that_is_not_on_screen_fails(video: Path, tmp_path: Path, capsys):
    plan = tmp_path / "shots.json"
    plan.write_text(json.dumps({"shots": GOOD, "cuts": "hard"}), encoding="utf-8")
    assert kinearc_cli.main(["shots", str(plan)]) == 0
    assert json.loads(capsys.readouterr().out)["pictures_compared"] is False
    assert kinearc_cli.main(["shots", str(plan), "--video", str(video), "--out_dir", str(tmp_path)]) == 1
    res = json.loads(capsys.readouterr().out)
    assert [i["message"] for i in res["issues"]] == ["Shots 2 and 3 look the same on screen."]
    assert (tmp_path / "shots.png").is_file()


def test_the_final_check_uses_the_storyboard(video: Path, tmp_path: Path):
    plan = tmp_path / "shots.json"
    plan.write_text(json.dumps({"shots": GOOD, "cuts": "hard"}), encoding="utf-8")
    base = [str(video), "--workflow", "music-led", "--out_dir", str(tmp_path)]
    project_check.main(base)
    assert "storyboard" in json.loads((tmp_path / "check.json").read_text(encoding="utf-8"))["not_checked"]
    assert project_check.main([*base, "--shots", str(plan)]) == 1
    got = json.loads((tmp_path / "check.json").read_text(encoding="utf-8"))["checks"]["storyboard"]
    assert got["passed"] is False and "look the same" in got["problems"][0]


def test_a_rushed_plan_is_refused():
    assert "RUSHED" in codes([{**GOOD[n % 4], "hero_as": f"thing {n}", "start": n * 1.2, "end": (n + 1) * 1.2} for n in range(6)])
    assert "RUSHED" not in codes([{**GOOD[n % 4], "hero_as": f"thing {n}", "start": n * 2, "end": (n + 1) * 2} for n in range(4)])


def test_hard_cuts_fail_and_a_moving_change_does_not(video: Path, tmp_path: Path, capsys):
    plan = tmp_path / "shots.json"
    plan.write_text(json.dumps({"shots": GOOD}), encoding="utf-8")
    kinearc_cli.main(["shots", str(plan), "--video", str(video), "--out_dir", str(tmp_path)])
    res = json.loads(capsys.readouterr().out)
    assert res["hard_cuts"] == [1.0, 3.0] and "HARD_CUTS" in {i["code"] for i in res["issues"]}
    wipe = tmp_path / "wipe.mp4"
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i", "color=white:s=216x384:r=30:d=2", "-f", "lavfi", "-i", "color=black:s=216x384:r=30:d=2", "-filter_complex", "xfade=transition=wipeleft:duration=0.5:offset=1", "-pix_fmt", "yuv420p", str(wipe)], check=True)
    assert shot_check.hard_cuts(str(wipe))[0] == []
