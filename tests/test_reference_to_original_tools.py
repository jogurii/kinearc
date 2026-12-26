import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import beat_sync  # noqa: E402
import ear_check as ear  # noqa: E402
import kinearc_cli  # noqa: E402
import micro_audit  # noqa: E402
import sfx_balance  # noqa: E402
import song_forge  # noqa: E402

W, H, N = 240, 192, 40


def _video(path: Path, draw, n: int = N, fps: int = 60) -> str:
    raw = b"".join(draw(i).tobytes() for i in range(n))
    subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-c:v", "libx264", "-qp", "4", "-pix_fmt", "yuv444p", str(path)],
        input=raw, check=True,
    )
    return str(path)


def _scene(bounce=True, dot=True, smear=0):
    def draw(i):
        f = np.full((H, W, 3), 230, np.uint8)
        y = 90 - (round(3 * np.sin((i - 18) / 5 * np.pi)) if bounce and 18 <= i <= 23 else 0)
        f[y : y + 30, 40:46] = 20
        f[y : y + 30, 60:66] = 20
        if dot:
            f[40:48, 180:188] = (30, 60, 240)
        if smear:
            line = np.convolve(np.pad((f[120, :, 0] < 100).astype(float), smear, "edge"), np.ones(2 * smear + 1) / (2 * smear + 1), "valid")
            f[y : y + 30] = np.where(line[None, :, None] > 0, 230 - 210 * line[None, :, None], f[y : y + 30]).astype(np.uint8)
        return f

    return draw


@pytest.fixture(scope="module")
def ref_video(tmp_path_factory):
    return _video(tmp_path_factory.mktemp("v") / "ref.mp4", _scene())


def _findings(ref, clone):
    z, info = micro_audit.scan(ref, clone)
    return micro_audit.find(z, info["width"], info["height"]), info


def test_micro_audit_is_silent_on_an_identical_clone(ref_video):
    found, info = _findings(ref_video, ref_video)
    assert found == [] and info["frames_ref"] == info["frames_clone"] == N


def test_micro_audit_finds_a_missing_dot_where_it_is(ref_video, tmp_path):
    found, _ = _findings(ref_video, _video(tmp_path / "c.mp4", _scene(dot=False)))
    hit = next(f for f in found if f["kind"] == "content")
    assert abs(hit["x"] - 184) <= 36 and abs(hit["y"] - 44) <= 36


def test_micro_audit_finds_a_bounce_that_is_not_followed(ref_video, tmp_path):
    found, _ = _findings(ref_video, _video(tmp_path / "c.mp4", _scene(bounce=False)))
    hits = [f for f in found if f["kind"] == "shift"]
    assert hits and all(17 <= f["frame"] <= 25 for f in hits)


def test_micro_audit_strips_match_a_single_pass(monkeypatch):
    rng = np.random.default_rng(1)
    a, b = (np.kron(rng.integers(0, 255, (24, 30, 3), np.uint8), np.ones((8, 8, 1), np.uint8)) for _ in range(2))
    strips = micro_audit.measure(a, b)
    whole = np.stack(list(micro_audit._maps(a, b, 0, H, 10, 8)))
    assert np.allclose(strips[0], whole[0])


def test_micro_audit_cli_writes_sheet_and_loupe(ref_video, tmp_path):
    clone = _video(tmp_path / "c.mp4", _scene(dot=False))
    assert kinearc_cli.main(["micro-audit", ref_video, clone, "--out_dir", str(tmp_path)]) == 0
    assert kinearc_cli.main(["micro-audit", ref_video, clone, "--out_dir", str(tmp_path), "--loupe", "3,4", "--box", "160,20,220,80"]) == 0
    assert (tmp_path / "micro_audit.png").stat().st_size and (tmp_path / "loupe.png").stat().st_size
    with pytest.raises(ValueError, match="--box"):
        kinearc_cli.main(["micro-audit", ref_video, clone, "--loupe", "3", "--box", "0,0,9999,10"])


def test_beat_sync_separates_followed_and_ignored_hits(tmp_path):
    def draw(i):
        f = np.full((H, W, 3), 40, np.uint8)
        f[:, i % W] = 60
        if 60 <= i < 66:
            f[:] = 200
        return f

    cells, fps, seam = beat_sync.motion(_video(tmp_path / "b.mp4", draw, n=150))
    res = beat_sync.check(cells, fps, {"kick": [1.0, 2.0]})["kick"]
    assert fps == 60 and seam > 0
    assert res["checked"] == 2 and res["weak"] == [2.0]


def test_beat_sync_sees_a_small_landing_inside_a_flowing_picture(tmp_path):
    """Noise streams through the lower half all the time; a box above travels and stops dead on each hit."""
    rng = np.random.default_rng(3)
    stream = np.repeat(np.repeat(rng.integers(0, 255, (24, 420), np.uint8), 4, 0), 4, 1)
    hits = [0.5 + 0.4 * k for k in range(10)]

    def draw(i):
        f = np.full((H, W, 3), 40, np.uint8)
        f[96:] = stream[:, 5 * i : 5 * i + W][..., None]
        k = min(9, max(0, int(np.ceil(i / 24 - 1.25))))
        left = max(0, round(hits[k] * 60) - i)
        x = (20 if k % 2 else 180) + (1 if k % 2 else -1) * min(12, left) * 13
        f[20:60, x : x + 40] = 230
        return f

    cells, fps, _ = beat_sync.motion(_video(tmp_path / "f.mp4", draw, n=280))
    on = beat_sync.check(cells, fps, {"kick": hits})["kick"]
    late = beat_sync.check(cells, fps, {"kick": [t + 0.1 for t in hits]})["kick"]
    assert on["match"] >= 0.85 and abs(on["median_offset_frames"]) <= 2
    assert late["match"] < beat_sync.MIN_MATCH


def test_beat_sync_reads_every_hit_format(tmp_path):
    p = tmp_path / "h.json"
    for data, want in (([1, 2], {"hits": [1, 2]}), ({"kick": [1]}, {"kick": [1]}), ({"hits": {"sub": [3]}, "bpm": 1}, {"sub": [3]}), ([{"file": "a", "time": 4}], {"hits": [4]})):
        p.write_text(json.dumps(data), encoding="utf-8")
        assert beat_sync.read_hits(str(p)) == want


@pytest.fixture(scope="module")
def song(tmp_path_factory):
    d = tmp_path_factory.mktemp("song")
    (d / "score.json").write_text(json.dumps(song_forge.EXAMPLE), encoding="utf-8")
    info = song_forge.build(str(d / "score.json"), str(d / "out"))
    return d / "out", info


def test_song_is_repeatable_and_stays_below_the_ceiling(song, tmp_path):
    out, info = song
    assert info["seconds"] == 12.0 and -2.0 < info["peak_db"] <= -1.4
    song_forge.build(str(out.parent / "score.json"), str(tmp_path))
    assert (tmp_path / "song.wav").read_bytes() == (out / "song.wav").read_bytes()


def test_song_hits_are_where_the_sound_is(song):
    out, _ = song
    kicks = json.loads((out / "hits.json").read_text(encoding="utf-8"))["kick"]
    stem = np.abs(ear.load(out / "stems" / "kick.wav")).max(1)
    for t in kicks:
        i = int(t * ear.SR)
        assert stem[i : i + 960].max() > 20 * stem[max(0, i - 960) : max(1, i - 48)].max()


def test_song_loop_transposes_chords_and_glides():
    items = [{"loop": [[0, 1, 40, 38]], "from": 4, "every": 2, "times": 2, "transpose": [0, 5]}]
    assert song_forge.expand("bass", items) == [[4, 1, 40, 38], [6, 1, 45, 43]]
    assert song_forge.expand("chord", [{"loop": [[0, 1, [60, 64]]], "transpose": 2}]) == [[0, 1, [62, 66]]]


def test_song_rejects_unknown_tracks_and_late_events():
    with pytest.raises(ValueError, match="flute"):
        song_forge.render({"bpm": 120, "beats": 4, "tracks": {"flute": []}})
    with pytest.raises(ValueError, match="outside"):
        song_forge.render({"bpm": 120, "beats": 4, "tracks": {"kick": [[5]]}})


def test_map_finds_the_tempo_of_a_built_song(song):
    res = ear.sound_map(song[0] / "song.wav")
    assert abs(res["bpm"] - 120) < 1 and res["bpm_estimated"]
    assert abs(sum(res["band_share_pct"].values()) - 100) < 1
    assert ear.sound_map(song[0] / "song.wav", 60)["bpm"] == 60


def test_copy_gets_closer_with_more_detail(song, tmp_path):
    src = str(song[0] / "song.wav")
    rough, close = (ear.copy(src, str(tmp_path / f"{d}.wav"), d) for d in (16, 40))
    assert close["residual_db"] < rough["residual_db"] - 10
    res = ear.compare(src, str(tmp_path / "40.wav"), clone=True)
    assert res["audible"]["2048"]["above_by_3db_pct"] < 1 and res["waveform_match"]["mid"] > 0.99


def test_transform_is_exact():
    x = np.random.default_rng(0).standard_normal((2, 96))
    k = np.arange(96) + 0.5
    assert np.allclose(ear.dct4(x), x @ (np.sqrt(2 / 96) * np.cos(np.pi / 96 * np.outer(k, k))))


def test_overlap_flags_a_transposed_copy_and_passes_new_notes(tmp_path):
    tune = [[i * 0.5, 0.4, p, p] for i, p in enumerate((60, 64, 62, 67, 65, 69, 64, 60))]
    copy = [[t, d, a + 3, b + 3] for t, d, a, b in tune]
    new = [[i * 0.75, 0.4, p, p] for i, p in enumerate((60, 59, 55, 57, 52, 53, 50, 48))]
    files = {n: tmp_path / f"{n}.json" for n in ("ref", "copy", "new")}
    for n, v in (("ref", tune), ("copy", copy), ("new", new)):
        files[n].write_text(json.dumps({"bass": [], "melody": v}), encoding="utf-8")
    assert kinearc_cli.main(["ear", "overlap", str(files["ref"]), str(files["copy"])]) == 1
    assert kinearc_cli.main(["ear", "overlap", str(files["ref"]), str(files["new"])]) == 0


def test_notes_follow_a_plain_melody(tmp_path):
    score = {"bpm": 120, "beats": 8, "tracks": {"lead": [[i * 2, 1.5, p] for i, p in enumerate((69, 72, 76, 74))]}}
    (tmp_path / "s.json").write_text(json.dumps(score), encoding="utf-8")
    song_forge.build(str(tmp_path / "s.json"), str(tmp_path / "o"))
    got = [n for n in ear.notes(str(tmp_path / "o" / "song.wav"))["melody"] if n[1] > 0.3]
    assert [round(n[2]) for n in got] == [69, 72, 76, 74]


def test_abx_page_has_a_control_and_no_leaked_answer(song, tmp_path):
    src = song[0] / "song.wav"
    take = tmp_path / "take.wav"
    ear.save(take, ear.load(src) * 0.5)
    res = ear.abx(str(src), [str(take)], str(tmp_path / "t.html"), each=3)
    html = (tmp_path / "t.html").read_text(encoding="utf-8")
    assert res["questions"] == 6 and "(control)" in html and "__" not in html.split("const DATA=")[0]


def test_sfx_balance_lifts_covered_sounds(song, tmp_path):
    t = np.arange(4800) / ear.SR
    ear.save(tmp_path / "tick.wav", 0.02 * np.sin(2 * np.pi * 2000 * t) * np.exp(-t / 0.02))
    cues = [{"file": "tick.wav", "time": 1.0}, {"file": "tick.wav", "time": 8.0, "main": True}]
    (tmp_path / "cues.json").write_text(json.dumps(cues), encoding="utf-8")
    out = {}
    for level in ("soft", "medium"):
        args = ["sfx-balance", "--song", str(song[0] / "song.wav"), "--cues", str(tmp_path / "cues.json"), "--out_dir", str(tmp_path / level), "--level", level]
        assert kinearc_cli.main(args) == 0
        out[level] = json.loads((tmp_path / level / "cues_balanced.json").read_text(encoding="utf-8"))
        assert np.abs(ear.load(tmp_path / level / "mix.wav")).max() <= 10 ** (-1.4 / 20)
    assert out["medium"][0]["volume"] > out["soft"][0]["volume"]
    assert abs(out["soft"][0]["clearance_db"] - 8) < 1.5
    with pytest.raises(ValueError, match="outside"):
        sfx_balance.balance(ear.load(song[0] / "song.wav"), [{"file": "tick.wav", "time": 99}], tmp_path, "soft")


def _loud_then_quiet_song() -> np.ndarray:
    """Four seconds of dense noise, the 2nd and 4th 30 dB quieter."""
    x = np.random.default_rng(3).normal(0, 0.12, (ear.SR * 4, 1)) * np.ones((1, 2))
    x[ear.SR : ear.SR * 2] *= 10 ** (-30 / 20)
    x[ear.SR * 3 :] *= 10 ** (-30 / 20)
    return x


def _knock(path: Path, hz: float = 1500) -> None:
    t = np.arange(4800) / ear.SR
    ear.save(path, 0.5 * np.sin(2 * np.pi * hz * t) * np.exp(-t / 0.02))


def test_sfx_balance_keeps_one_sound_at_a_steady_level(tmp_path):
    for take in (1, 2, 3, 4):
        _knock(tmp_path / f"knock_{take}.wav", 1400 + 40 * take)
    cues = [{"file": f"knock_{i + 1}.wav", "time": i + 0.4, "sound": "knock"} for i in range(4)]
    unnamed = [{k: v for k, v in c.items() if k != "sound"} for c in cues]
    for given in (cues, unnamed):
        done, _, _ = sfx_balance.balance(_loud_then_quiet_song(), given, tmp_path, "medium")
        db = [20 * np.log10(c["volume"]) for c in done]
        assert max(db) - min(db) <= 6.1
        assert db[0] > db[1], "a louder passage still asks for a little more"


def test_sfx_balance_main_hit_stands_above_the_other_effects(tmp_path):
    _knock(tmp_path / "knock.wav")
    _knock(tmp_path / "slam.wav", 900)
    cues = [{"file": "knock.wav", "time": 0.2}, {"file": "knock.wav", "time": 0.5}, {"file": "slam.wav", "time": 0.8, "main": True}]
    for level in ("soft", "medium", "strong"):
        done, _, _ = sfx_balance.balance(_loud_then_quiet_song(), cues, tmp_path, level)
        db = [20 * np.log10(c["volume"]) for c in done]
        assert db[2] - max(db[:2]) >= 4.9


def test_sfx_balance_measures_cover_in_the_finished_mix(tmp_path):
    t = np.arange(ear.SR * 2) / ear.SR
    song = 0.2 * np.sin(2 * np.pi * 1500 * t)[:, None] * np.ones((1, 2))
    _knock(tmp_path / "knock.wav")
    cues = [{"file": "knock.wav", "time": 0.5}]
    got = {}
    for level in ("medium", "strong"):
        done, _, under = sfx_balance.balance(song, cues, tmp_path, level)
        got[level] = done[0]["clearance_db"]
    assert got["strong"] > got["medium"] + 0.5
    loud = 0.9 * np.sin(2 * np.pi * 1500 * t)[:, None] * np.ones((1, 2))
    assert sfx_balance.balance(loud, cues, tmp_path, "soft")[0][0]["covered"] is True
    assert sfx_balance.balance(song * 0.05, cues, tmp_path, "soft")[0][0]["covered"] is False


def test_sfx_balance_3band_carving_preserves_sub_bass(tmp_path):
    n = ear.SR * 2
    t = np.arange(n) / ear.SR
    bass = 0.25 * np.sin(2 * np.pi * 80 * t)
    mid = 0.25 * np.sin(2 * np.pi * 1000 * t)
    song = np.column_stack([bass + mid, bass + mid])
    fx_t = np.arange(int(ear.SR * 0.4)) / ear.SR
    ear.save(tmp_path / "hit.wav", 0.6 * np.sin(2 * np.pi * 1000 * fx_t))
    cues = [{"file": "hit.wav", "time": 0.8, "main": True}]
    _, _, carved = sfx_balance.balance(song, cues, tmp_path, "medium", carve=True)
    _, _, full = sfx_balance.balance(song, cues, tmp_path, "medium", carve=False)

    def band_rms(sig: np.ndarray, lo: float, hi: float) -> float:
        seg = sig[int(ear.SR * 0.85) : int(ear.SR * 1.15), 0]
        f = np.fft.rfftfreq(len(seg), 1 / ear.SR)
        p = np.abs(np.fft.rfft(seg)) ** 2
        return float(np.sqrt(p[(f >= lo) & (f <= hi)].sum()))

    # 3-band carving keeps 80 Hz bass ~3 dB louder than fullband ducking while carving 1000 Hz mid
    assert 20 * np.log10(band_rms(carved, 50, 120) / band_rms(full, 50, 120)) > 2.5
    assert 20 * np.log10(band_rms(carved, 800, 1200) / band_rms(song, 800, 1200)) < -3.0
