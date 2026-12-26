"""`kinearc next` keeps the order of work, and a full render waits for the owner's approvals."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import kinearc_cli  # noqa: E402
import manifest_forge as mf  # noqa: E402
import next_step as ns  # noqa: E402

GOOD_SHOTS = [
    {"start": 0, "end": 2, "hero_as": "a dot", "action": "hops on the clap", "place": "chat", "framing": "close", "hero_size": 0.3, "cause": "opening"},
    {"start": 2, "end": 4, "hero_as": "a drop", "action": "falls on the kick", "place": "bathroom", "framing": "wide", "hero_size": 0.15, "cause": "the bubble melts"},
]


@pytest.fixture
def piece(tmp_path: Path) -> Path:
    assert mf.main(["init", str(tmp_path / "piece"), "--workflow", "music-led", "--title", "Dots"]) == 0
    return tmp_path / "piece"


def give(folder: Path, name: str, text: str = "x") -> str:
    (folder / name).write_text(text, encoding="utf-8")
    return name


def up_to_film(piece: Path) -> None:
    data = ns.load(piece / ns.MANIFEST)
    data["steps"] = {s: {"pick": "yes"} for s in ("concept", "look", "song-style", "song")}
    (piece / ns.MANIFEST).write_text(json.dumps(data), encoding="utf-8")


@pytest.mark.parametrize("workflow", mf.WORKFLOWS)
def test_every_step_prints_a_real_section(workflow: str) -> None:
    steps = ns.STEPS[workflow]
    assert [s.name for s in steps if s.name in ("film", "final")] == ["film", "final"] and steps[-1].name == "final"
    for s in steps:
        assert len(ns.section(mf.WORKFLOWS[workflow]["guide"], s.heading)) > 80


def test_without_a_manifest_it_explains_how_to_start(tmp_path: Path, capsys) -> None:
    assert ns.main([str(tmp_path)]) == 0
    assert "manifest init" in capsys.readouterr().out


def test_steps_come_in_order_with_the_owners_words(piece: Path, capsys) -> None:
    assert ns.main([str(piece)]) == 0
    assert "step 1 of 7, concept" in capsys.readouterr().out
    assert ns.main([str(piece), "--done", "song", "--pick", "nice"]) == 1
    plan = give(piece, "shot_plan.json", json.dumps({"shots": GOOD_SHOTS}))
    assert ns.main([str(piece), "--done", "concept", "--file", plan]) == 1
    assert "--pick" in capsys.readouterr().err
    assert ns.main([str(piece), "--done", "concept", "--file", plan, "--pick", "number 1"]) == 0
    out = capsys.readouterr().out
    assert "step 2 of 7, look" in out and "concept: number 1" in out
    assert ns.load(piece / ns.MANIFEST)["gates"]["gate1_brief"] == {"approved": True, "pick": "number 1"}


def test_a_weak_plan_or_an_unexplained_song_is_not_recorded(piece: Path, capsys) -> None:
    weak = give(piece, "weak.json", json.dumps({"shots": [{**s, "hero_as": "a dot", "framing": "close", "place": "chat"} for s in GOOD_SHOTS]}))
    assert ns.main([str(piece), "--done", "concept", "--file", weak, "--pick", "ok"]) == 1
    assert "does not pass" in capsys.readouterr().err
    up_to_film(piece)
    assert ns.main([str(piece), "--redo", "song"]) == 0
    sources = give(piece, "song_sources.json", json.dumps({"song": "gone.wav", "parts": []}))
    assert ns.main([str(piece), "--done", "song", "--file", sources, "--pick", "ok"]) == 1


def test_a_look_is_approved_from_a_picture(piece: Path) -> None:
    up_to_film(piece)
    assert ns.main([str(piece), "--redo", "look"]) == 0
    assert ns.main([str(piece), "--done", "look", "--file", give(piece, "scene.html"), "--pick", "b"]) == 1
    assert ns.main([str(piece), "--done", "look", "--file", give(piece, "b.png"), "--pick", "b"]) == 0


def test_only_optional_steps_can_be_skipped(piece: Path) -> None:
    assert ns.main([str(piece), "--skip", "concept", "--why", "hurry"]) == 1
    up_to_film(piece)
    assert ns.main([str(piece), "--done", "film", "--file", give(piece, "film.mp4")]) == 0
    assert ns.main([str(piece), "--skip", "effects"]) == 1
    assert ns.main([str(piece), "--skip", "effects", "--why", "song only"]) == 0
    failed = give(piece, "check.json", json.dumps({"checks": {"beats": {"passed": False, "problems": ["weak"]}}}))
    assert ns.main([str(piece), "--done", "final", "--file", failed, "--pick", "ok"]) == 1
    passed = give(piece, "check.json", json.dumps({"checks": {"file": {"passed": True}}}))
    assert ns.main([str(piece), "--done", "final", "--file", passed, "--pick", "good"]) == 0
    assert ns.current(ns.load(piece / ns.MANIFEST)) is None


def test_redo_reopens_everything_after_it(piece: Path) -> None:
    up_to_film(piece)
    assert ns.main([str(piece), "--redo", "look"]) == 0
    data = ns.load(piece / ns.MANIFEST)
    assert ns.missing_before_film(data) == ["look", "song-style", "song"] and "concept" in data["steps"]


def test_gates_approved_by_hand_still_count(piece: Path) -> None:
    for gate in ("gate1_brief", "gate2_styleframes", "gate3_audio"):
        assert mf.main(["lock", str(piece / ns.MANIFEST), "--path", f"gates.{gate}.approved", "--value", "true"]) == 0
    assert ns.missing_before_film(ns.load(piece / ns.MANIFEST)) == []


def test_full_render_waits_and_a_draft_is_half_size(piece: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    scene = piece / give(piece, "scene.html", "<!doctype html><html></html>")
    loose = tmp_path / "loose" / "deep"
    loose.mkdir(parents=True)
    loose_scene = loose / give(loose, "scene.html", "<!doctype html><html></html>")
    ran: list[list[str]] = []
    monkeypatch.setattr(kinearc_cli, "_require_engine_and_node", lambda: "node")
    monkeypatch.setattr(kinearc_cli, "_run_streaming_node", lambda cmd, env, stream_stdout: ran.append(cmd) or 0)

    def render(path: Path, *more: str) -> int:
        return kinearc_cli.main(["render", "--project", str(path), "--out", str(tmp_path / "o.mp4"), *more])

    with pytest.raises(ValueError, match="Not approved yet: concept, look, song-style, song"):
        render(scene)
    with pytest.raises(ValueError, match="no workflow yet"):
        render(loose_scene)
    assert not ran
    assert render(scene, "--draft", "--scale", "2") == 0 and ran[-1][ran[-1].index("--scale") + 1] == "0.5"
    assert render(loose_scene, "--no-workflow", "test") == 0
    up_to_film(piece)
    assert render(scene) == 0 and ran[-1][ran[-1].index("--scale") + 1] == "1.0"
