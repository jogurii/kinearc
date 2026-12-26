import json
from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import ear_check as ear  # noqa: E402
import kinearc_cli  # noqa: E402
import sfx_hybrid as hybrid  # noqa: E402

SR = hybrid.SR


@pytest.fixture()
def knocks(tmp_path: Path) -> Path:
    """Two hits in one recording: 400 Hz at 0.2 s, 900 Hz at 0.7 s."""
    x = np.zeros((SR, 2))
    for start, f in ((0.2, 400), (0.7, 900)):
        t = np.arange(int(0.2 * SR)) / SR
        x[int(start * SR) : int(start * SR) + len(t)] += (0.6 * np.exp(-t / 0.05) * np.sin(2 * np.pi * f * t))[:, None]
    ear.save(tmp_path / "knock.wav", x)
    return tmp_path / "knock.wav"


def main_pitch(x):
    return np.argmax(np.abs(np.fft.rfft(x[:, 0], SR)))


def write(tmp_path, spec):
    p = tmp_path / "sounds.json"
    p.write_text(json.dumps(spec), encoding="utf-8")
    return str(p)


def test_each_hit_in_a_recording_can_be_picked_and_starts_at_once(knocks):
    a, b = hybrid.recording(knocks, 0, 0.12), hybrid.recording(knocks, 1, 0.12)
    assert main_pitch(a) == pytest.approx(400, abs=15) and main_pitch(b) == pytest.approx(900, abs=15)
    assert np.argmax(np.abs(a[:, 0]) > 0.3) < 0.01 * SR


def test_grains_gather_towards_the_landing(knocks):
    x = hybrid.grains([knocks], 0.4, 80, 0.8, seed=1)
    e = (x**2).sum(1)
    assert e[int(0.2 * SR) :].sum() > 3 * e[: int(0.2 * SR)].sum()
    assert np.array_equal(x, hybrid.grains([knocks], 0.4, 80, 0.8, seed=1))


def test_steps_follow_the_chord_that_sounds(tmp_path, monkeypatch):
    played = []
    monkeypatch.setattr(hybrid.Synth, "note", lambda self, settings, midi, length: played.append(midi) or np.ones((int(length * SR), 2)))
    layers = [{"tone": "bell", "step": 1}, {"tone": "pop", "step": 5, "octave": -1}]
    spec = {"chords": [[2, [50, 53, 57]], [0, [60, 64, 67]]], "sounds": [{"time": t, "sound": "a", "layers": layers} for t in (0.5, 2)]}
    hybrid.build(write(tmp_path, spec), tmp_path / "o")
    assert played == [64, 67, 53, 57]


def test_the_command_writes_cues_that_the_mix_can_read(knocks, tmp_path, capsys):
    spec = {"sounds": [{"time": 1, "sound": "Big land", "main": True, "layers": [{"file": "knock.wav", "bright": 6}]}, {"time": 0.5, "sound": "stream", "pan": 0.2, "layers": [{"grains": ["knock.wav"]}]}]}
    assert kinearc_cli.main(["sfx-hybrid", write(tmp_path, spec), "--out_dir", str(tmp_path / "o")]) == 0
    assert json.loads(capsys.readouterr().out)["main"] == 1
    cues = json.loads((tmp_path / "o" / "cues.json").read_text(encoding="utf-8"))
    assert [(c["file"], c["time"], c.get("main")) for c in cues] == [("00_stream.wav", 0.5, None), ("01_big_land.wav", 1, True)]
    assert all((tmp_path / "o" / c["file"]).is_file() for c in cues)


def test_a_tone_without_a_chord_says_what_to_do(tmp_path, capsys):
    spec = {"sounds": [{"time": 0, "sound": "a", "layers": [{"tone": "bell"}]}]}
    assert kinearc_cli.main(["sfx-hybrid", write(tmp_path, spec), "--out_dir", str(tmp_path / "o")]) == 1
    assert "No chord sounds" in capsys.readouterr().err
