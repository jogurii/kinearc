"""A song made another way than the guide asks must not reach the owner without a reason."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import project_check  # noqa: E402
import song_forge  # noqa: E402
import song_sources  # noqa: E402

AI = {"from": "one_shot", "made_with": "local_ai"}
SYNTH = {"from": "synth", "with": "Surge XT"}


@pytest.fixture()
def folder(tmp_path: Path) -> Path:
    for name, length in (("song", 8), ("kick", 0.4), ("pluck", 0.6), ("loop", 7)):
        song_forge.save(tmp_path / f"{name}.wav", np.zeros((int(length * song_forge.SR), 2)))
    return tmp_path


def sources(folder: Path, melody: list, drums: list | None = None, **extra: str) -> Path:
    parts = [
        {"part": "kick", "role": "drums", "layers": drums or [{**AI, "file": "kick.wav"}]},
        {"part": "lead", "role": "melody", "layers": melody},
        {"part": "bass", "role": "bass", "layers": [SYNTH]},
    ]
    path = folder / "song_sources.json"
    path.write_text(json.dumps({"song": "song.wav", "parts": parts, **extra}), encoding="utf-8")
    return path


def test_the_main_way_passes(folder: Path) -> None:
    r = song_sources.check(str(sources(folder, [{**AI, "file": "pluck.wav"}, SYNTH])))
    assert r["passed"] and r["main_way"] and "tell_the_owner" not in r


@pytest.mark.parametrize("melody", ([SYNTH], [{"from": "code"}]))
def test_another_way_needs_a_reason(folder: Path, melody: list) -> None:
    r = song_sources.check(str(sources(folder, melody)))
    assert not r["passed"] and "lead" in r["problems"][0]
    r = song_sources.check(str(sources(folder, melody, other_way="The owner asked for a pure synth lead.")))
    assert r["passed"] and not r["main_way"] and "lead" in r["tell_the_owner"]["differs"][0]


def test_a_machine_without_a_gpu_has_other_ways(folder: Path) -> None:
    def made(maker: str | None, **extra: str) -> dict:
        shot = {"from": "one_shot", "made_with": maker}
        return song_sources.check(str(sources(folder, [{**shot, "file": "pluck.wav"}, SYNTH], [{**shot, "file": "kick.wav"}], **extra)))

    assert made("colab")["passed"]
    assert not made("licensed")["passed"]
    r = made("licensed", other_way="This PC has no GPU and the owner does not want Colab.")
    assert r["passed"] and not r["main_way"] and r["one_shots"] == ["licensed"]
    assert not made(None, other_way="x")["passed"]


@pytest.mark.parametrize("file", ("loop.wav", "gone.wav"))
def test_a_reason_does_not_excuse_a_loop_or_a_missing_file(folder: Path, file: str) -> None:
    r = song_sources.check(str(sources(folder, [SYNTH], [{**AI, "file": file}], other_way="x")))
    assert not r["passed"] and file in r["problems"][0]


def test_song_build_writes_sources_that_still_need_a_reason(tmp_path: Path) -> None:
    score = tmp_path / "score.json"
    score.write_text(json.dumps({"bpm": 120, "beats": 4, "tracks": {"kick": [[0]], "lead": [[1, 0.5, 72]], "bass": [[0, 1, 33]]}}), encoding="utf-8")
    song_forge.build(str(score), str(tmp_path / "out"))
    r = song_sources.check(str(tmp_path / "out" / "song_sources.json"))
    assert not r["passed"] and len(r["problems"]) == 1 and "kick" in r["problems"][0]


def test_final_check_fails_when_the_sources_were_forgotten(folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(project_check, "file_check", lambda *a: {"passed": True, "problems": []})
    monkeypatch.setattr(project_check, "beat_check", lambda *a: {"passed": True, "problems": []})
    args = ["x.mp4", "--workflow", "music-led", "--hits", "hits.json", "--out_dir", str(folder / "o")]
    assert project_check.main(args) == 1
    good = sources(folder, [{**AI, "file": "pluck.wav"}, SYNTH])
    assert project_check.main([*args, "--song-sources", str(good)]) == 0
