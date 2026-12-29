import json
import os
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))


def test_ai_bridge_env_override_and_gpu_lock(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import ai_bridge

    monkeypatch.setenv("KINEARC_AI_DIR", str(tmp_path / "custom_ai"))
    assert ai_bridge.get_ai_base_dir() == (tmp_path / "custom_ai").resolve()

    with ai_bridge.gpu_slot_lock(timeout_sec=5.0, base_dir=tmp_path / "custom_ai") as lock_path:
        assert lock_path.is_file()


def test_voice_engine_presets_and_emphasis_parsing() -> None:
    import voice_engine

    vid_id, lang_id = voice_engine.resolve_voice_name("id-male")
    assert lang_id == "id" and vid_id == "id-ID-ArdiNeural"

    vid_en, lang_en = voice_engine.resolve_voice_name("en-male")
    assert lang_en == "en" and "Andrew" in vid_en

    clean, emph = voice_engine.parse_emphasis_tokens("Rem otomatis langsung *mengunci* rel dalam *milidetik*!")
    assert clean == "Rem otomatis langsung mengunci rel dalam milidetik!"
    assert emph == {"mengunci", "milidetik"}


def test_storyboard_compiler_chunks_keywords_and_manifest(tmp_path: Path) -> None:
    import storyboard_compiler

    scene_dir = tmp_path / "scenes"
    scene_dir.mkdir(parents=True, exist_ok=True)
    (scene_dir / "main.html").write_text("<!doctype html><html></html>", encoding="utf-8")

    audio_dir = tmp_path / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    voice_wav = audio_dir / "voice.wav"
    voice_wav.write_bytes(b"RIFFdemo")

    words_json = audio_dir / "words.json"
    words_json.write_text(
        json.dumps(
            {
                "language": "id",
                "engine": "edge",
                "voice": "id-ID-ArdiNeural",
                "duration": 6.0,
                "beats": [
                    {"id": "hook", "start": 0.0, "end": 2.4, "duration": 2.4, "text": "Pernah kepikiran kabel putus?"},
                    {"id": "brake", "start": 2.5, "end": 6.0, "duration": 3.5, "text": "Rem langsung mengunci rel."},
                ],
                "words": [
                    {"word": "Pernah", "start": 0.05, "end": 0.4, "beat_id": "hook", "emphasis": False},
                    {"word": "kepikiran", "start": 0.42, "end": 0.9, "beat_id": "hook", "emphasis": False},
                    {"word": "kabel", "start": 0.95, "end": 1.35, "beat_id": "hook", "emphasis": True},
                    {"word": "putus?", "start": 1.4, "end": 2.1, "beat_id": "hook", "emphasis": True},
                    {"word": "Rem", "start": 2.55, "end": 2.8, "beat_id": "brake", "emphasis": False},
                    {"word": "langsung", "start": 2.85, "end": 3.3, "beat_id": "brake", "emphasis": False},
                    {"word": "mengunci", "start": 3.35, "end": 4.0, "beat_id": "brake", "emphasis": True},
                    {"word": "rel.", "start": 4.05, "end": 4.5, "beat_id": "brake", "emphasis": False},
                ],
            }
        ),
        encoding="utf-8",
    )

    spec_path = tmp_path / "storyboard.json"
    spec_path.write_text(
        json.dumps(
            {
                "title": "Test Short",
                "scene": "scenes/main.html",
                "loudnorm": True,
                "beats": [
                    {"id": "hook", "narration": "Pernah kepikiran *kabel* *putus*?", "sfx": "air_whoosh_deep.wav"},
                    {
                        "id": "brake",
                        "narration": "Rem langsung *mengunci* rel.",
                        "keyword_sfx": [{"word": "mengunci", "event": "brake_lock", "file": "sub_impact.wav", "offset": -0.02}],
                    },
                ],
            }
        ),
        encoding="utf-8",
    )

    res = storyboard_compiler.compile_storyboard(
        spec_path,
        tmp_path,
        words_json=words_json,
        voice_wav=voice_wav,
        synth_if_missing=False,
    )
    assert res["ok"] is True
    assert res["keyword_events"]["brake_lock"] == pytest.approx(3.35, abs=0.01)
    assert res["caption_chunks"] >= 2
    assert res["cue_count"] == 2
    proj = json.loads((tmp_path / "kinearc.project.json").read_text(encoding="utf-8"))
    assert proj["audio"]["loudnorm"] is True
    assert proj["scenes"][0]["duration"] == 6.0


def test_media_forge_cutout_vfx_and_audition(tmp_path: Path) -> None:
    import media_forge

    # Create a solid magenta-background test image with a blue square subject
    img = np.zeros((160, 160, 3), dtype=np.uint8)
    img[:, :] = (255, 0, 255)
    img[45:115, 45:115] = (220, 120, 30)
    src = tmp_path / "raw.png"
    cv2.imwrite(str(src), img)

    cut_out = tmp_path / "sticker.png"
    res = media_forge.make_sticker_cutout(src, cut_out, size=256, outline_px=6, shadow=True)
    assert res["ok"] is True
    rgba = cv2.imread(str(cut_out), cv2.IMREAD_UNCHANGED)
    assert rgba is not None and rgba.shape == (256, 256, 4)
    assert int(rgba[2, 2, 3]) == 0  # Corner background removed cleanly
    assert int(rgba[128, 128, 3]) > 240  # Center subject opaque

    vfx_out = tmp_path / "ring.png"
    vres = media_forge.generate_vfx_texture("shockwave_ring", vfx_out, size=128)
    assert vres["ok"] is True and vfx_out.is_file()

    (tmp_path / "take1.wav").write_bytes(b"RIFF")
    ares = media_forge.build_audition_page(tmp_path)
    assert ares["clips"] == 1 and (tmp_path / "index.html").is_file()


def test_validate_manifest_plate_and_loudnorm_and_e2e_render(tmp_path: Path) -> None:
    import kinearc_cli

    # Create a tiny solid blue 8-frame MP4 plate via ffmpeg
    plate_mp4 = tmp_path / "plate.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=0x1040c0:s=160x160:r=10:d=0.4",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(plate_mp4),
        ],
        check=True,
        capture_output=True,
    )

    overlay_html = tmp_path / "overlay.html"
    overlay_html.write_text(
        """<!doctype html>
<html><body style="margin:0;overflow:hidden;background:transparent;">
<canvas id="c" width="160" height="160" style="width:100vw;height:100vh;display:block;"></canvas>
<script>
const c = document.getElementById("c");
const ctx = c.getContext("2d");
const seek = (t) => {
  ctx.clearRect(0, 0, 160, 160);
  ctx.fillStyle = "#ff2020";
  ctx.fillRect(50, 50, 60, 60);
};
const ready = Promise.resolve().then(() => seek(0));
window.TOTAL = 0.4;
window.ready = ready;
window.renderAt = seek;
window.kinearc = { totalDuration: 0.4, ready, seek };
</script></body></html>""",
        encoding="utf-8",
    )

    proj = tmp_path / "kinearc.project.json"
    proj.write_text(
        json.dumps(
            {
                "fps": 10,
                "width": 160,
                "height": 160,
                "scenes": [{"path": "overlay.html", "plate": "plate.mp4", "duration": 0.4}],
            }
        ),
        encoding="utf-8",
    )

    validated = kinearc_cli.validate_manifest(proj)
    assert validated["scenes"][0]["plate"] == str(plate_mp4.resolve())

    out_mp4 = tmp_path / "hybrid.mp4"
    rc = kinearc_cli.main(["render", "--project", str(proj), "--out", str(out_mp4), "--crf", "18", "--no-workflow", "test"])
    assert rc == 0 and out_mp4.is_file()

    # Verify center pixel is red overlay while corner pixel preserves blue plate!
    cap = cv2.VideoCapture(str(out_mp4))
    ok, frame = cap.read()
    cap.release()
    assert ok and frame is not None
    corner_bgr = frame[10, 10]
    center_bgr = frame[80, 80]
    assert int(corner_bgr[0]) > 140 and int(corner_bgr[2]) < 50  # Blue plate visible in corner
    assert int(center_bgr[2]) > 180 and int(center_bgr[0]) < 60  # Red HUD overlay in center


def test_sfx_suite_layer_board_library_and_reference(tmp_path: Path) -> None:
    import sfx_suite

    # Build a synthetic library sound
    lib_dir = tmp_path / "lib" / "MetalPack"
    lib_dir.mkdir(parents=True)
    t = np.arange(int(0.4 * sfx_suite.SR)) / sfx_suite.SR
    ping = 0.5 * np.sin(2.0 * np.pi * 920.0 * t) * np.exp(-t * 12.0)
    src_wav = lib_dir / "Steel Clamp Hit.wav"
    sfx_suite.write_wav_mono(src_wav, ping, sfx_suite.SR)

    idx = sfx_suite.index_library(tmp_path / "lib", rebuild=True)
    assert idx["count"] == 1
    hits = sfx_suite.search_library(tmp_path / "lib", ["steel clamp"])
    assert len(hits) == 1 and hits[0]["name"] == "Steel Clamp Hit"

    recipe = {
        "name": "clamp_blend",
        "kind": "impact",
        "drive": 1.25,
        "layers": [
            {"file": "lib/MetalPack/Steel Clamp Hit.wav", "pitch": 1.05},
            {"synth": "thump", "freq": 68, "len_ms": 130, "gain_db": -6},
            {"synth": "click", "len_ms": 14, "gain_db": -10},
        ],
    }
    layered = tmp_path / "clamp_blend.wav"
    lres = sfx_suite.render_layer_recipe(recipe, layered, tmp_path)
    assert lres["ok"] is True and layered.is_file() and not lres["flags"]

    bres = sfx_suite.render_sound_board(
        {
            "title": "Test Board",
            "moments": [{"id": "01_lock", "kind": "impact", "takes": [{"file": "lib/MetalPack/Steel Clamp Hit.wav"}], "blends": [recipe]}],
        },
        tmp_path / "board",
        tmp_path,
    )
    assert bres["ok"] is True and Path(bres["page"]).is_file()

    rres = sfx_suite.analyze_reference_sfx(layered, tmp_path / "ref_out", top=4)
    assert rres["ok"] is True and Path(rres["page"]).is_file()


def test_trend_radar_scoring_and_blender_anchors_schema(tmp_path: Path) -> None:
    import blender_anchors
    import trend_radar

    sc_hi, angle_hi = trend_radar.score_short_potential("Why does a nuclear submarine never crush?")
    sc_lo, _ = trend_radar.score_short_potential("Daily schedule note")
    assert sc_hi > sc_lo and "3D" in angle_hi

    rec = blender_anchors.AnchorRecorder(width=1080, height=1920, fps=60)
    rec.tracks["otis_brake"] = [{"t": 0.0, "x": 320.0, "y": 1020.0, "visible": True}]
    out_p = rec.save(tmp_path / "anchors_2d.json")
    loaded = json.loads(out_p.read_text(encoding="utf-8"))
    assert loaded["width"] == 1080 and loaded["tracks"]["otis_brake"][0]["x"] == 320.0


def test_bgm_forge_and_cover_forge(tmp_path: Path) -> None:
    import bgm_forge
    import cover_forge

    bgm_wav = tmp_path / "bgm_tension.wav"
    bres = bgm_forge.synthesize_mood_bgm("tension", bgm_wav, bars=4)
    assert bres["ok"] is True and bgm_wav.is_file() and bres["duration_s"] > 4.0

    # Synthetic vertical clip -> auto cover thumbnail
    vid = tmp_path / "clip.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=0x16243a:s=360x640:r=10:d=0.6",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", str(vid),
        ],
        check=True,
        capture_output=True,
    )
    cover_png = tmp_path / "cover.png"
    cres = cover_forge.generate_cover(vid, cover_png, title="WHY LIFTS NEVER FALL", badge="ENGINEERING")
    assert cres["ok"] is True and cover_png.is_file() and cres["width"] == 360 and cres["height"] == 640


def test_v42_profiles_envelope_asset3d_camera_audit_publish_and_craft_js(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import asset3d_forge
    import audio_mix
    import blender_camera_fx
    import publish_pack
    import retention_audit
    import voice_engine

    # 1. Named voice profile CRUD + voice envelope extraction
    monkeypatch.setenv("KINEARC_VOICES_DIR", str(tmp_path / "voices"))
    sr = 48000
    t = np.linspace(0.0, 0.5, int(sr * 0.5), endpoint=False, dtype=np.float32)
    sig = (0.35 * np.sin(2.0 * np.pi * 220.0 * t)).astype(np.float32)
    ref_wav = tmp_path / "ref.wav"
    voice_engine._write_wav_48k_stereo(ref_wav, sig)

    monkeypatch.setattr(voice_engine.local_ai_forge, "find_tool", lambda: None)
    saved = voice_engine.save_voice_profile("host_id", engine="auto", lang="id", ref_audio=ref_wav, ref_text="Halo dunia")
    assert saved["ok"] is True
    loaded = voice_engine.load_voice_profile("host_id")
    assert loaded["engine"] == "chatterbox" and Path(loaded["ref_audio_path"]).is_file()
    voice_engine.save_voice_profile("no_clip", engine="auto", lang="id")
    assert voice_engine.load_voice_profile("no_clip")["engine"] == "edge"
    voice_engine.delete_voice_profile("no_clip")
    saved_en = voice_engine.save_voice_profile("host_en", engine="auto", lang="en", ref_audio=ref_wav, ref_text="Hello world")
    assert saved_en["ok"] is True and voice_engine.load_voice_profile("host_en")["engine"] == "chatterbox"
    assert len(voice_engine.list_voice_profiles()) == 2
    voice_engine.delete_voice_profile("host_en")
    assert len(voice_engine.list_voice_profiles()) == 1

    words_p = tmp_path / "words.json"
    words_p.write_text(json.dumps({"words": [{"word": "Halo", "start": 0.05, "end": 0.40, "emphasis": True}]}), encoding="utf-8")
    env = voice_engine.extract_voice_envelope(ref_wav, words_json=words_p, out_json=tmp_path / "env.json", fps=60)
    assert env["frame_count"] == 30 and max(env["amp"]) > 0.5 and (tmp_path / "env.json").is_file()
    voice_engine.delete_voice_profile("host_id")
    assert voice_engine.list_voice_profiles() == []

    # 2. Audio voice polish + tunable sidechain ducking
    bgm_wav = tmp_path / "bgm.wav"
    voice_engine._write_wav_48k_stereo(bgm_wav, (0.2 * np.sin(2.0 * np.pi * 110.0 * t)).astype(np.float32))
    mixed_wav = tmp_path / "mixed.wav"
    res_mix = subprocess.run(
        [
            sys.executable, str(SCRIPTS_DIR / "audio_mix.py"), "mix",
            "--voice", str(ref_wav), "--bgm", str(bgm_wav),
            "--voice-polish", "--duck-ratio", "5.5", "--duck-release", "280",
            "--out", str(mixed_wav),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert res_mix.returncode == 0 and mixed_wav.is_file()

    # 3. Asset3D procedural clay mannequin .glb + turntable HTML scene
    glb_out = tmp_path / "mannequin.glb"
    scene_out = tmp_path / "mannequin_orbit.html"
    ares = asset3d_forge.build_procedural_prop("mannequin", glb_out)
    assert ares["ok"] is True and glb_out.is_file() and ares["triangles"] > 100
    html_p = asset3d_forge.emit_turntable_scene(glb_out, scene_out, preset="orbit")
    assert html_p.is_file() and (tmp_path / "kinearc-glb3d.js").is_file()

    # 4. Blender camera physics math
    loc, tgt, roll = blender_camera_fx.apply_camera_physics((0.0, -8.0, 1.0), (0.0, 0.0, 0.0), 1.05, handheld=0.3, impacts=(1.0,))
    assert loc != (0.0, -8.0, 1.0) and abs(roll) > 0.0 and blender_camera_fx.damped_spring(0.3) > 0.5

    # 5. Retention audit & publish pack
    tl_p = tmp_path / "timeline.json"
    tl_p.write_text(
        json.dumps(
            {
                "title": "Kenapa Lift Tidak Jatuh",
                "language": "id",
                "duration": 6.0,
                "caption_style": "karaoke-pill",
                "keyword_events": {"lock": 3.0},
                "beats": [
                    {"id": "hook", "start": 0.0, "end": 3.2, "duration": 3.2, "text": "Kabel putus?"},
                    {"id": "payoff", "start": 3.2, "end": 6.0, "duration": 2.8, "text": "Rem Otis langsung mengunci!"},
                ],
                "captions": [{"start": 0.0, "end": 1.2, "text": "Kabel putus?", "words": [{"word": "Kabel"}, {"word": "putus?"}]}],
                "words": [{"word": "Kabel", "start": 0.0, "end": 0.5}, {"word": "putus", "start": 1.5, "end": 2.0}],
            }
        ),
        encoding="utf-8",
    )
    aud = retention_audit.audit_timeline(tl_p)
    codes = {i["code"] for i in aud["issues"]}
    assert {"SLOW_HOOK", "PILL_SLOP", "DEAD_AIR"} <= codes and aud["score"] < 100

    pack = publish_pack.generate_publish_pack(tl_p, out_dir=tmp_path)
    assert pack["ok"] is True and Path(pack["json_path"]).is_file() and Path(pack["md_path"]).is_file()
    assert "tiktok" in pack["platforms"] and "instagram_reels" in pack["platforms"] and "youtube_shorts" in pack["platforms"]

    # 6. Verify all new ES craft modules parse cleanly in Node.js
    for js_mod in (
        "kinearc-captions.js",
        "kinearc-overlay-engine.js",
        "kinearc-character.js",
        "kinearc-camera-fx.js",
        "kinearc-explainer2d.js",
        "kinearc-stage-dom.js",
    ):
        chk = subprocess.run(["node", "--check", str(REPO_ROOT / "assets" / "craft" / js_mod)], capture_output=True, text=True)
        assert chk.returncode == 0, f"Syntax error in {js_mod}: {chk.stderr}"


def test_v43_multimood_voice_sfx_duck_and_face_hybrid(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import face_hybrid_forge
    import voice_engine

    # 1. Multi-mood voice profile (`save_voice_mood` + `load_voice_profile(..., mood=...)`)
    monkeypatch.setenv("KINEARC_VOICES_DIR", str(tmp_path / "voices"))
    sr = 48000
    t = np.linspace(0.0, 0.5, int(sr * 0.5), endpoint=False, dtype=np.float32)
    sig_base = (0.35 * np.sin(2.0 * np.pi * 220.0 * t)).astype(np.float32)
    sig_exc = (0.35 * np.sin(2.0 * np.pi * 330.0 * t)).astype(np.float32)
    ref_base = tmp_path / "base.wav"
    ref_exc = tmp_path / "excited.wav"
    voice_engine._write_wav_48k_stereo(ref_base, sig_base)
    voice_engine._write_wav_48k_stereo(ref_exc, sig_exc)

    voice_engine.save_voice_profile("creator", engine="chatterbox", lang="id", ref_audio=ref_base, ref_text="Halo santai")
    mres = voice_engine.save_voice_mood("creator", "excited", ref_audio=ref_exc, ref_text="Wah keren banget!")
    assert mres["ok"] is True and mres["mood"] == "excited"
    prof_exc = voice_engine.load_voice_profile("creator", mood="excited")
    assert prof_exc["active_mood"] == "excited" and prof_exc["ref_text"] == "Wah keren banget!"
    assert Path(prof_exc["ref_audio_path"]).is_file()

    # 2. Voice-first SFX sidechain ducking (`audio_mix.py mix --sfx-duck --sfx_vol`)
    cues_p = tmp_path / "cues.json"
    cues_p.write_text(json.dumps([{"file": str(ref_exc), "time": 0.05, "volume": 0.25}]), encoding="utf-8")
    mixed_p = tmp_path / "mixed_duck.wav"
    res_mix = subprocess.run(
        [
            sys.executable, str(SCRIPTS_DIR / "audio_mix.py"), "mix",
            "--voice", str(ref_base),
            "--sfx", str(cues_p),
            "--sfx-duck",
            "--sfx_vol", "0.70",
            "--out", str(mixed_p),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert res_mix.returncode == 0 and mixed_p.is_file() and mixed_p.stat().st_size > 1000

    # 3. Mode 2 & Mode 3 Face/Hybrid workflow (`face_hybrid_forge.prepare` + `compose`)
    raw_vid = tmp_path / "raw_talk.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "color=c=0x1e293b:s=640x360:r=30:d=1.0",
            "-f", "lavfi", "-i", "sine=frequency=260:sample_rate=48000:duration=1.0",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
            str(raw_vid),
        ],
        check=True,
        capture_output=True,
    )
    work_dir = tmp_path / "hybrid_proj"
    prep = face_hybrid_forge.prepare_talking_head(raw_vid, work_dir, skip_align=True, trim_pauses=False)
    assert prep["ok"] is True and Path(prep["face_plate"]).is_file() and Path(prep["envelope_json"]).is_file()

    cards_p = tmp_path / "cards.json"
    cards_p.write_text(json.dumps([{"start": 0.1, "end": 0.8, "title": "DEMO.JS", "lines": ["> 100% Coded"]}]), encoding="utf-8")
    comp = face_hybrid_forge.compose_face_project(
        prep["face_plate"],
        work_dir,
        mode="hybrid",
        words_json=prep["words_json"],
        voice_wav=prep["voice_wav"],
        cards_json=cards_p,
        hook_title="TEST HOOK",
    )
    assert comp["ok"] is True and Path(comp["project"]).is_file() and Path(comp["scene"]).is_file()
    assert (work_dir / "scenes" / "kinearc-explainer2d.js").is_file()
    proj_data = json.loads(Path(comp["project"]).read_text(encoding="utf-8"))
    assert proj_data["scenes"][0]["plate"].endswith(".mp4")
    assert proj_data["audio"]["sfx_duck"] is True


def test_v50_auto_bpm_loop_despill_cutout_audition_profiles_and_docs(tmp_path: Path) -> None:
    import cv2
    import media_forge
    import retention_audit

    # 1. Pure-NumPy auto-BPM musical seam finder (drifted 115.4 BPM while requesting 120 BPM)
    sr = media_forge.SAMPLE_RATE
    m = np.zeros(int(26 * sr), dtype=np.float32)
    for k, tk in enumerate(np.arange(0.2, 25.2, 0.52)):
        idx = int(tk * sr)
        n = min(2000, m.size - idx)
        if n > 0:
            tt = np.arange(n, dtype=np.float32)
            m[idx : idx + n] += (1.0 if k % 4 == 0 else 0.4) * np.sin(2.0 * np.pi * (600 + 200 * (k % 4)) * tt / sr) * np.exp(-tt / 400.0)
    src_wav = tmp_path / "drifted_music.wav"
    media_forge._write_wav_48k(src_wav, np.stack([m, m], axis=1))
    loop_out = tmp_path / "loop.wav"
    lres = media_forge.make_seamless_loop(src_wav, loop_out, bpm=120.0, bars=4, start_sec=1.0, search=True, preview=True)
    assert lres["ok"] is True and loop_out.is_file() and Path(lres["preview"]).is_file()
    assert abs(lres["effective_bpm"] - 115.4) < 2.2

    # 2. Clean editorial cutout (`outline_px=0, shadow=False, despill=True`) + interactive Keep/Maybe/No audition page
    img = np.full((128, 128, 3), (255, 0, 255), dtype=np.uint8)
    cv2.circle(img, (64, 64), 36, (40, 120, 220), -1)
    raw_png = tmp_path / "char.png"
    out_png = tmp_path / "char_clean.png"
    cv2.imwrite(str(raw_png), img)
    cres = media_forge.make_sticker_cutout(raw_png, out_png, size=256, outline_px=0, shadow=False, despill=True)
    assert cres["ok"] is True and out_png.is_file()
    aud_html = media_forge.build_audition_page(tmp_path)
    html_txt = Path(aud_html["out"]).read_text(encoding="utf-8")
    assert "Copy Picks JSON" in html_txt and "setV(this,'keep')" in html_txt

    # 3. Mode-aware retention audit (`human-explainer` passes calm beats & flags rushed beats)
    calm_tl = tmp_path / "calm.json"
    calm_tl.write_text(
        json.dumps(
            {
                "duration": 18.0,
                "caption_style": "editorial-clean",
                "beats": [
                    {"id": "b1", "start": 0.0, "end": 6.0, "duration": 6.0},
                    {"id": "b2", "start": 6.4, "end": 12.2, "duration": 5.8},
                    {"id": "b3", "start": 12.6, "end": 18.0, "duration": 5.4},
                ],
                "captions": [{"start": 0.0, "end": 1.2, "text": "Tenang santai", "words": [{"word": "Tenang"}, {"word": "santai"}]}],
                "words": [{"word": "Tenang", "start": 0.0, "end": 0.5}, {"word": "santai", "start": 1.3, "end": 1.8}],
            }
        ),
        encoding="utf-8",
    )
    res_calm = retention_audit.audit_timeline(calm_tl, profile="human-explainer")
    assert res_calm["passed"] is True and res_calm["score"] == 100

    rushed_tl = tmp_path / "rushed.json"
    rushed_tl.write_text(
        json.dumps(
            {
                "duration": 4.0,
                "caption_style": "editorial-clean",
                "beats": [
                    {"id": "b1", "start": 0.0, "end": 2.0, "duration": 2.0},
                    {"id": "b2", "start": 2.0, "end": 4.0, "duration": 2.0},
                ],
                "captions": [],
                "words": [],
            }
        ),
        encoding="utf-8",
    )
    res_rushed = retention_audit.audit_timeline(rushed_tl, profile="human-explainer")
    assert "RUSHED_PACING" in {i["code"] for i in res_rushed["issues"]}

    # 4. Unified v5.0 design system & 5 modular style profiles present
    assert (REPO_ROOT / "references" / "design-system.md").is_file()
    for prof in ("editorial-ui-data.md", "illustrated-explainer.md", "clipper-talking-head.md", "hybrid-face-coded.md", "3d-breakdown-and-map.md"):
        assert (REPO_ROOT / "references" / "styles" / prof).is_file()


def test_voxcpm_makes_all_beats_in_one_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import voice_engine

    monkeypatch.setenv("KINEARC_VOICES_DIR", str(tmp_path / "voices"))
    tone = (0.35 * np.sin(2.0 * np.pi * 220.0 * np.linspace(0.0, 0.5, 24000, endpoint=False))).astype(np.float32)
    clip, calm = tmp_path / "clip.wav", tmp_path / "calm.wav"
    voice_engine._write_wav_48k_stereo(clip, tone)
    voice_engine._write_wav_48k_stereo(calm, tone)
    monkeypatch.setattr(voice_engine.local_ai_forge, "find_tool", lambda: Path("local_ai.py"))
    voice_engine.save_voice_profile("me", lang="id", ref_audio=clip, ref_text="Halo dunia")
    voice_engine.save_voice_mood("me", "calm", ref_audio=calm, ref_text="Pelan saja")
    assert voice_engine.load_voice_profile("me")["engine"] == "voxcpm"

    runs = []

    def fake_run(jobs, out_dir, where, gpu_lock):
        runs.append((jobs, where))
        Path(out_dir).mkdir(parents=True, exist_ok=True)
        for job in jobs:
            voice_engine._write_wav_48k_stereo(Path(out_dir) / f"{job['name']}_1.wav", tone)

    monkeypatch.setattr(voice_engine.local_ai_forge, "run", fake_run)
    beats = [
        {"narration": "Satu *dua*"},
        {"narration": ""},
        {"narration": "Tiga", "voice_mood": "calm"},
        {"narration": "Empat", "voice_style": "Excited"},
    ]
    res = voice_engine.synthesize_beats(beats, tmp_path / "o.wav", tmp_path / "o.json", voice="profile:me", whisper_model="none", where="colab")
    assert res["beat_count"] == 3 and res["engine"] == "voxcpm" and res["voice"] == "profile:me" and len(runs) == 1 and runs[0][1] == "colab"
    first, second, third = runs[0][0]
    assert first["prompt"] == "Satu dua" and first["voice_text"] == "Halo dunia" and "style" not in first
    assert second["voice_text"] == "Pelan saja" and second["voice"] != first["voice"]
    assert third["style"] == "Excited" and "voice_text" not in third
