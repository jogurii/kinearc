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
    data["steps"] = {s: {"pick": "yes"} for s in ("concept", "look", "song-style", "song", "rough")}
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
    assert "step 1 of 8, concept" in capsys.readouterr().out
    assert ns.main([str(piece), "--done", "song", "--pick", "nice"]) == 1
    plan = give(piece, "shot_plan.json", json.dumps({"shots": GOOD_SHOTS}))
    assert ns.main([str(piece), "--done", "concept", "--file", plan]) == 1
    assert "--pick" in capsys.readouterr().err
    assert ns.main([str(piece), "--done", "concept", "--file", plan, "--pick", "number 1"]) == 0
    out = capsys.readouterr().out
    assert "step 2 of 8, look" in out and "concept: number 1" in out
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
    assert ns.main([str(piece), "--done", "film", "--file", give(piece, "film.mp4")]) == 1
    assert ns.main([str(piece), "--done", "film", "--file", "film.mp4", "--pick", "yes"]) == 0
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
    assert ns.missing_before_film(data) == ["look", "song-style", "song", "rough"] and "concept" in data["steps"]


def test_gates_approved_by_hand_still_count(piece: Path) -> None:
    for gate in ("gate1_brief", "gate2_styleframes", "gate3_audio"):
        assert mf.main(["lock", str(piece / ns.MANIFEST), "--path", f"gates.{gate}.approved", "--value", "true"]) == 0
    assert ns.missing_before_film(ns.load(piece / ns.MANIFEST)) == ["rough"]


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

    with pytest.raises(ValueError, match="Not approved yet: concept, look, song-style, song, rough"):
        render(scene)
    with pytest.raises(ValueError, match="no workflow yet"):
        render(loose_scene)
    assert not ran
    assert render(scene, "--draft", "--scale", "2") == 0 and ran[-1][ran[-1].index("--scale") + 1] == "0.5"
    assert render(loose_scene, "--no-workflow", "test") == 0
    up_to_film(piece)
    assert render(scene) == 0 and ran[-1][ran[-1].index("--scale") + 1] == "1.0"
    with pytest.raises(ValueError, match="has not answered"):
        render(scene)
    assert render(scene, "--draft") == 0
    assert ns.main([str(piece), "--fix", "move the name up"]) == 0 and render(scene) == 0
    assert ns.main([str(piece), "--reject", "too still"]) == 0
    with pytest.raises(ValueError, match="Not approved yet: rough"):
        render(scene)


def test_a_failed_render_needs_no_answer(piece: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    up_to_film(piece)
    monkeypatch.setattr(kinearc_cli, "_require_engine_and_node", lambda: "node")
    monkeypatch.setattr(kinearc_cli, "_run_streaming_node", lambda cmd, env, stream_stdout: 1)
    scene = piece / give(piece, "scene.html", "<!doctype html><html></html>")
    assert kinearc_cli.main(["render", "--project", str(scene), "--out", str(tmp_path / "o.mp4")]) == 1
    assert ns.render_block(scene) is None


def test_an_approved_film_renders_freely(piece: Path) -> None:
    up_to_film(piece)
    ns.note_render(piece / "scene.html", "o.mp4")
    assert ns.render_block(piece / "scene.html")
    assert ns.main([str(piece), "--done", "film", "--file", give(piece, "film.mp4"), "--pick", "yes"]) == 0
    ns.note_render(piece / "scene.html", "o4k.mp4")
    assert ns.render_block(piece / "scene.html") is None


def test_a_refused_film_goes_back_and_its_reason_stays(piece: Path, capsys) -> None:
    up_to_film(piece)
    ns.note_render(piece / "scene.html", "v1.mp4")
    assert ns.main([str(piece), "--reject", " "]) == 1
    assert ns.main([str(piece), "--reject", "x", "--back-to", "effects"]) == 1
    assert ns.main([str(piece), "--reject", "only pans left and right"]) == 0
    out = capsys.readouterr().out
    assert "step 5 of 8, rough" in out and "only pans left and right" in out and "Motion-Energy" in out
    assert ns.main([str(piece), "--reject", "wrong idea", "--back-to", "concept"]) == 0
    data = ns.load(piece / ns.MANIFEST)
    assert ns.missing_before_film(data) == ["concept", "look", "rough"] and "song" in data["steps"]
    assert ns.main([str(piece), "--reject", "the beat is off", "--back-to", "song"]) == 0
    assert "song" in ns.missing_before_film(ns.load(piece / ns.MANIFEST))


def test_small_changes_run_out(piece: Path) -> None:
    up_to_film(piece)
    assert ns.main([str(piece), "--fix", "bigger"]) == 1
    for n in range(ns.FIX_LIMIT + 1):
        ns.note_render(piece / "scene.html", f"v{n}.mp4")
        assert ns.main([str(piece), "--fix", "bigger"]) == (0 if n < ns.FIX_LIMIT else 1)


def test_a_rough_version_is_a_video(piece: Path) -> None:
    up_to_film(piece)
    assert ns.main([str(piece), "--redo", "rough"]) == 0
    assert ns.main([str(piece), "--done", "rough", "--file", give(piece, "rough.png"), "--pick", "ok"]) == 1
    assert ns.main([str(piece), "--done", "rough", "--file", give(piece, "rough.mp4"), "--pick", "ok"]) == 0


def test_other_workflows_render_without_waiting(tmp_path: Path) -> None:
    folder = tmp_path / "talk"
    assert mf.main(["init", str(folder), "--workflow", "narrated", "--title", "T"]) == 0
    ns.note_render(folder / "scene.html", "part1.mp4")
    assert "unanswered_render" not in ns.load(folder / ns.MANIFEST)


def test_artcraft_piece_gets_its_own_guide_and_takes_exports(piece: Path, capsys) -> None:
    up_to_film(piece)
    assert ns.main([str(piece), "--use", "artcraft"]) == 0
    assert "From references/artcraft.md" in capsys.readouterr().out
    assert ns.main([str(piece), "--fix", "move the name up"]) == 1
    assert ns.main([str(piece), "--fix", "move the name up", "--file", "missing.mp4"]) == 1
    assert ns.main([str(piece), "--fix", "move the name up", "--file", give(piece, "export.mp4")]) == 0
    assert ns.load(piece / ns.MANIFEST)["answers"][-1]["file"] == "export.mp4"
    capsys.readouterr()
    assert ns.main([str(piece), "--use", "code"]) == 0
    assert "From references/artcraft.md" not in capsys.readouterr().out


@pytest.mark.parametrize("heading", sorted(set(ns.ARTCRAFT_SECTIONS.values())))
def test_artcraft_sections_exist(heading: str) -> None:
    assert len(ns.section(ns.ARTCRAFT, heading)) > 80


def test_layers_wait_for_the_same_approvals_as_a_render(piece: Path) -> None:
    (piece / "s.html").write_text("<html></html>", encoding="utf-8")
    project = piece / "kinearc.project.json"
    project.write_text(json.dumps({"width": 320, "height": 180, "fps": 30, "scenes": [{"path": "s.html", "duration": 1}]}), encoding="utf-8")
    with pytest.raises(ValueError, match="Not approved yet"):
        kinearc_cli.main(["layers", "--project", str(project), "--out_dir", str(piece / "clips")])
