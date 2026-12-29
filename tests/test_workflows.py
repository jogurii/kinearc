"""Every workflow must point to guides, looks, checks and commands that exist, and the checks must catch real faults."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import kinearc_cli  # noqa: E402
import manifest_forge as mf  # noqa: E402
import project_check  # noqa: E402
import sfx_balance  # noqa: E402
import sfx_craft  # noqa: E402
import sfx_suite as suite  # noqa: E402

SR = suite.SR
SKILL = (ROOT / "SKILL.md").read_text(encoding="utf-8")
GUIDES = [ROOT / "SKILL.md", ROOT / "references/index.md", ROOT / "references/sourcing.md", ROOT / "references/build-and-check.md", ROOT / "references/sound-effects.md", *sorted((ROOT / "references/workflows").glob("*.md"))]


def sh(*args: str) -> None:
    subprocess.run(["ffmpeg", "-nostdin", "-y", "-v", "error", *args], check=True)


@pytest.mark.parametrize("name", mf.WORKFLOWS)
def test_workflow_is_wired_end_to_end(name: str) -> None:
    wf = mf.WORKFLOWS[name]
    guide = (ROOT / wf["guide"]).read_text(encoding="utf-8")
    assert f"`{name}`" in SKILL and wf["guide"] in SKILL
    assert f"--workflow {name}" in guide and "kinearc_cli.py check" in guide
    for gate in range(1, 5):
        assert f"Gate {gate}" in guide
    for style in wf["styles"]:
        assert (ROOT / f"references/styles/{style}.md").is_file() and f"`{style}`" in guide
        row = next(ln for ln in SKILL.splitlines() if ln.startswith("|") and f"styles/{style}.md" in ln)
        assert name in row.split("|")[3]
    table = (ROOT / "references/build-and-check.md").read_text(encoding="utf-8")
    for check in wf["checks"]:
        assert f"| `{check}` |" in table


def test_no_guide_or_style_is_left_out() -> None:
    used = {s for wf in mf.WORKFLOWS.values() for s in wf["styles"]}
    assert used == set(mf.VALID_STYLES) == {p.stem for p in (ROOT / "references/styles").glob("*.md")}
    assert {wf["guide"] for wf in mf.WORKFLOWS.values()} == {f"references/workflows/{p.name}" for p in (ROOT / "references/workflows").glob("*.md")}


@pytest.mark.parametrize("doc", GUIDES, ids=lambda p: p.name)
def test_guides_name_only_real_files_and_commands(doc: Path) -> None:
    text = doc.read_text(encoding="utf-8")
    for ref in re.findall(r"`((?:references|assets|scripts|engine)/[\w./-]+\.\w+)`", text):
        if ref != "references/asset-list.md":
            assert (ROOT / ref).is_file(), ref
    known = set(kinearc_cli.PASSTHROUGH_SCRIPTS) | {"render", "stills", "layers", "doctor", "init", "pack", "keyframes"}
    for cmd in re.findall(r"(?:`kinearc|kinearc_cli\.py) ([a-z][\w-]*)", text):
        assert cmd in known, f"{doc.name}: {cmd}"


def test_manifest_stores_workflow_and_rejects_wrong_looks() -> None:
    m = mf.default_manifest("T", "pixel-retro-animated", "9:16", "music-led")
    assert not mf.validate_manifest(m) and m["workflow"] == "music-led"
    assert mf.validate_manifest(mf.default_manifest("T", "clipper-talking-head", "9:16", "music-led"))
    assert not mf.validate_manifest(mf.default_manifest("T", None, "9:16", "clone-study"))


def test_old_manifests_keep_working() -> None:
    for style, expected in (("editorial-ui-data", "narrated"), ("hybrid-face-coded", "footage")):
        m = mf.default_manifest("T", style)
        del m["workflow"]
        assert mf.workflow_of(m) == expected and not mf.validate_manifest(m)


def hits(path: Path, freqs: list[float]) -> None:
    rng = np.random.default_rng(3)
    x = np.zeros(int(SR * (len(freqs) + 0.5)))
    t = np.arange(int(SR * 0.4)) / SR
    for i, f in enumerate(freqs):
        s = int(SR * (i + 0.2))
        x[s : s + len(t)] += (np.sin(2 * np.pi * f * t) + 0.2 * rng.standard_normal(len(t))) * np.exp(-t * 12) * (1 - 0.1 * i)
    suite.write_wav_mono(path, x * 0.5)


def test_sfx_takes_differ_are_tuned_and_never_repeat_in_a_row(tmp_path: Path) -> None:
    hits(tmp_path / "wood block.wav", [400, 430, 460, 490])
    spec = {"land": {"takes": 4, "layers": [{"role": "body", "find": ["wood block"], "tune": 69}, {"role": "attack", "file": "wood block.wav"}]}}
    (tmp_path / "sounds.json").write_text(json.dumps(spec), encoding="utf-8")
    (tmp_path / "events.json").write_text(json.dumps([{"sound": "land", "time": 0.2 * i} for i in range(12)]), encoding="utf-8")
    out = tmp_path / "sfx"
    assert suite.main(["build", str(tmp_path / "sounds.json"), "--library", str(tmp_path), "--events", str(tmp_path / "events.json"), "--out_dir", str(out)]) == 0
    bank = json.loads((out / "bank.json").read_text(encoding="utf-8"))["land"]
    assert bank["different_takes"] == 4 and bank["tuned"] == 4
    for f in bank["files"]:
        note = sfx_craft.pitch_of(suite.read_mono(out / f))
        assert note is not None and abs((note - 69 + 6) % 12 - 6) < 0.6
    cues = json.loads((out / "cues.json").read_text(encoding="utf-8"))
    assert all(a["file"] != b["file"] for a, b in zip(cues, cues[1:]))
    assert suite.main(["check", str(out / "cues.json")]) == 0


def test_sfx_check_reports_repeats_and_cut_off_files(tmp_path: Path) -> None:
    suite.write_wav_mono(tmp_path / "a.wav", 0.5 * np.sin(np.arange(SR // 5) * 0.21 + 0.4))
    res = sfx_craft.check([{"file": "a.wav", "time": 0.0}, {"file": "a.wav", "time": 0.2}], tmp_path)
    assert {i["code"] for i in res["issues"]} == {"SAME_TAKE_REPEATED", "CUT_OFF"}
    assert res["source_known"] == 0
    assert [i["code"] for i in sfx_craft.check([{"file": "gone.wav", "time": 0.0}], tmp_path)["issues"]] == ["MISSING"]


def test_check_fails_when_the_music_covers_an_effect(tmp_path: Path) -> None:
    x = 0.4 * np.sin(np.arange(9600) / 10) * np.hanning(9600)
    suite.write_wav_mono(tmp_path / "a.wav", x)
    cue = {"file": "a.wav", "time": 1.0}
    raw = sfx_craft.check([cue], tmp_path)
    assert raw["passed"] and raw["balance_measured"] is False
    clear = sfx_craft.check([{**cue, "clearance_db": 9.0, "covered": False}], tmp_path)
    assert clear["passed"] and clear["balance_measured"] is True
    hidden = sfx_craft.check([{**cue, "clearance_db": -3.0, "covered": True}], tmp_path)
    assert not hidden["passed"] and [i["code"] for i in hidden["issues"]] == ["COVERED"]


def test_effects_stay_under_speech(tmp_path: Path) -> None:
    n = sfx_balance.SR * 4
    t = np.arange(n) / sfx_balance.SR
    song = 0.3 * np.sin(2 * np.pi * 700 * t)[:, None].repeat(2, 1)
    voice = np.where(t < 2, 0.03 * np.sin(2 * np.pi * 220 * t), 0)[:, None].repeat(2, 1)
    hits(tmp_path / "hit.wav", [700])
    cues = [{"file": "hit.wav", "time": 0.5, "main": True}, {"file": "hit.wav", "time": 2.5, "main": True}]
    done, _, _ = sfx_balance.balance(song, cues, tmp_path, "medium", voice)
    assert done[0]["under_voice"] and not done[1]["under_voice"]
    loud = lambda y: float(sfx_balance.loud_50ms(y).max())
    for c in done:
        assert Path(c["file"]).is_file()
        effect = sfx_balance.load(c["file"]).mean(1) * c["volume"]
        assert loud(voice[: sfx_balance.SR].mean(1)) - loud(effect) == pytest.approx(10, abs=1.5)


@pytest.fixture(scope="module")
def clips(tmp_path_factory: pytest.TempPathFactory) -> Path:
    d = tmp_path_factory.mktemp("clips")
    src = ["-f", "lavfi", "-i", "testsrc2=s=216x384:r=30:d=2", "-f", "lavfi", "-i", "sine=f=300:d=2"]
    enc = ["-c:v", "libx264", "-crf", "8", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest"]
    sh(*src, *enc, str(d / "old.mp4"))
    sh(*src, "-vf", "drawbox=60:120:70:70:white:t=fill:enable='between(t,1,1.3)'", *enc, str(d / "new.mp4"))
    sh("-i", str(d / "old.mp4"), "-an", "-c", "copy", str(d / "mute.mp4"))
    return d


@pytest.mark.parametrize(("expect", "passes"), [("0.9-1.5", True), ("0.1-0.4", False)])
def test_check_finds_changes_outside_the_expected_seconds(clips: Path, tmp_path: Path, expect: str, passes: bool) -> None:
    project_check.main([str(clips / "new.mp4"), "--workflow", "music-led", "--previous", str(clips / "old.mp4"), "--expect", expect, "--out_dir", str(tmp_path)])
    res = json.loads((tmp_path / "check.json").read_text(encoding="utf-8"))
    assert res["checks"]["changes"]["passed"] is passes
    assert set(res["not_checked"]) == {"storyboard", "song", "beats", "effects", "song_overlap"}


def test_check_fails_without_sound_or_with_the_wrong_size(clips: Path, tmp_path: Path) -> None:
    m = tmp_path / "design-manifest.json"
    m.write_text(json.dumps(mf.default_manifest("T", "editorial-ui-data")), encoding="utf-8")
    assert project_check.main([str(clips / "mute.mp4"), "--manifest", str(m), "--out_dir", str(tmp_path)]) == 1
    problems = " ".join(json.loads((tmp_path / "check.json").read_text(encoding="utf-8"))["checks"]["file"]["problems"])
    assert "no sound" in problems and "216x384" in problems
