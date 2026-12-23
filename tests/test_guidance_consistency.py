from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "scripts"))

import retention_audit  # noqa: E402
import storyboard_compiler  # noqa: E402

SHOT_SHEET = REPO_ROOT / "references" / "director-shot-sheet.md"
OFF_SCREEN = [{"type": "label", "x": 5, "y": 10}]


def _codes(tmp_path: Path, beats: list[dict], profile: str = "human-explainer", **extra) -> set[str]:
    p = tmp_path / "timeline.json"
    p.write_text(json.dumps({"duration": beats[-1]["end"], "beats": beats, **extra}), encoding="utf-8")
    return {i["code"] for i in retention_audit.audit_timeline(p, profile=profile)["issues"]}


def _shots(count: int, total: float, per_scene: int) -> list[dict]:
    step = total / count
    return [
        {
            "id": f"S{i + 1:02d}",
            "scene_id": f"scene_{i // per_scene + 1:02d}",
            "start": i * step,
            "end": (i + 1) * step,
            "duration": step,
            "room": f"room{i // per_scene}",
            "framing": f"framing{i % 3}",
        }
        for i in range(count)
    ]


def test_storyboard_that_follows_the_shot_sheet_passes_the_audit(tmp_path: Path) -> None:
    beats = _shots(14, 50.0, per_scene=2)
    assert _codes(tmp_path, beats) == set()
    assert "RUSHED_PACING" in _codes(tmp_path, [{**b, "scene_id": b["id"]} for b in beats])


def test_one_scene_id_cannot_hide_a_camped_shot(tmp_path: Path) -> None:
    beats = _shots(3, 24.0, per_scene=3)
    assert "VISUAL_STAGNANCY" in _codes(tmp_path, beats)
    assert "VISUAL_STAGNANCY" not in _codes(tmp_path, beats, profile="cinematic")


def test_safe_zone_checks_every_beat_of_a_short_vertical_video(tmp_path: Path) -> None:
    beats = [
        {"id": "A", "start": 0.0, "end": 5.0, "overlays": OFF_SCREEN},
        {"id": "B", "start": 5.0, "end": 10.0},
    ]
    assert {"SAFE_ZONE_X", "SAFE_ZONE_Y"} <= _codes(tmp_path, beats, width=1080, height=1920)
    assert not {"SAFE_ZONE_X", "SAFE_ZONE_Y"} & _codes(tmp_path, beats, width=1920, height=1080)


def test_storyboard_compiler_keeps_scene_id(tmp_path: Path) -> None:
    words = {
        "duration": 4.0,
        "words": [{"word": "Hi", "start": 0.1, "end": 0.4, "beat_id": "S01"}],
        "beats": [{"id": "S01", "start": 0.0, "end": 4.0, "duration": 4.0}],
    }
    (tmp_path / "words.json").write_text(json.dumps(words), encoding="utf-8")
    spec = tmp_path / "storyboard.json"
    spec.write_text(json.dumps({"beats": [{"id": "S01", "scene_id": "scene_01", "text": "Hi"}]}), encoding="utf-8")
    res = storyboard_compiler.compile_storyboard(spec, tmp_path / "out", words_json=tmp_path / "words.json", synth_if_missing=False)
    assert json.loads(Path(res["timeline"]).read_text(encoding="utf-8"))["beats"][0]["scene_id"] == "scene_01"


@pytest.mark.parametrize("profile", sorted(retention_audit.AUDIT_PROFILES))
def test_pacing_table_matches_the_audit(profile: str) -> None:
    row = next(ln for ln in SHOT_SHEET.read_text(encoding="utf-8").splitlines() if ln.startswith(f"| `{profile}` |"))
    scene_min, shot_max = (float(re.search(r"[\d.]+", cell).group()) for cell in row.strip("| ").split("|")[-2:])
    limits = retention_audit.AUDIT_PROFILES[profile]
    assert (scene_min, shot_max) == (limits["min_avg_scene_sec"], limits["max_shot_sec"])


def test_guides_agree_on_gate_count_and_frame_fill() -> None:
    docs = [REPO_ROOT / "SKILL.md", REPO_ROOT / "README.md", *sorted((REPO_ROOT / "references").rglob("*.md"))]
    for doc in docs:
        text = doc.read_text(encoding="utf-8")
        assert not re.search(r"\b(3|three)[ -](creative |mandatory )?gates?\b", text, re.IGNORECASE), doc.name
        if doc.name != "design-system.md":
            assert not re.search(r"(70[-–]85|35[-–]40)%", text), f"{doc.name} repeats a frame-fill number"
