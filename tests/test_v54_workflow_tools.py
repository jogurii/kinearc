import base64
import io
import json
import re
import shutil
import subprocess
import sys
from unittest import mock
import wave
from pathlib import Path

import cv2
import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import align_captions  # noqa: E402
import board_forge  # noqa: E402
import catalog_forge  # noqa: E402
import kinearc_cli  # noqa: E402
import live_preview  # noqa: E402
import sprite_prep  # noqa: E402
import voice_engine  # noqa: E402


def _assert_inline_js_valid(html_text: str, tmp_path: Path, name: str) -> None:
    node = shutil.which("node")
    if not node:
        pytest.skip("node not available for JS syntax verification")
    match = re.search(r"<script>(.*?)</script>", html_text, re.DOTALL)
    assert match is not None, f"No <script> block found in {name}"
    js_file = tmp_path / f"{name}.js"
    js_file.write_text(match.group(1), encoding="utf-8")
    res = subprocess.run([node, "--check", str(js_file)], capture_output=True, text=True)
    assert res.returncode == 0, f"JS syntax error in {name}:\n{res.stderr}"


def test_align_captions_removes_asr_typos_and_broken_hyphens() -> None:
    script = "Kira-kira 1.000 kredit gratis, tapi diblokir di kata hi."
    asr = [
        {"word": "kira", "start": 0.0, "end": 0.2},
        {"word": "-kira", "start": 0.2, "end": 0.4},
        {"word": "1", "start": 0.4, "end": 0.55},
        {"word": ".000", "start": 0.55, "end": 0.75},
        {"word": "kredits", "start": 0.75, "end": 1.10},
        {"word": "gratis", "start": 1.10, "end": 1.45},
        {"word": "tapi", "start": 1.95, "end": 2.20},
        {"word": "diblokir", "start": 2.20, "end": 2.60},
        {"word": "di", "start": 2.60, "end": 2.75},
        {"word": "kata", "start": 2.75, "end": 3.00},
        {"word": "high", "start": 3.00, "end": 3.35},
    ]
    aligned = align_captions.align_script_words(script, asr)
    assert [w["word"] for w in aligned] == [
        "Kira-kira", "1.000", "kredit", "gratis,", "tapi", "diblokir", "di", "kata", "hi."
    ]
    chunks = align_captions.build_balanced_chunks(aligned, max_words=6, max_chars=34)
    assert len(chunks) >= 2
    full = " ".join(c["text"] for c in chunks)
    assert "Kira-kira" in full and "1.000" in full
    assert "kredits" not in full and " -kira" not in full


def test_board_forge_emits_valid_javascript(tmp_path: Path) -> None:
    spec = {
        "id": "gate2-test",
        "title": "Gate 2 Test Board",
        "groups": [
            {
                "id": "grade",
                "title": "Color Grade",
                "options": [{"code": "G1", "label": "Neutral", "recommended": True}],
            }
        ],
    }
    out = tmp_path / "board.html"
    board_forge.build_board(spec, out)
    text = out.read_text(encoding="utf-8")
    assert "lines.join('\\n')" in text
    _assert_inline_js_valid(text, tmp_path, "board_forge")


def test_live_preview_emits_valid_javascript(tmp_path: Path) -> None:
    out = tmp_path / "preview_live.html"
    live_preview.build_live_preview(
        scene_url="scene.html",
        duration=30.0,
        audio_url="preview_audio.mp3",
        shots=[{"label": "Hook", "time": 0.0}, {"label": "Ending", "time": 25.0}],
        out_path=out,
    )
    text = out.read_text(encoding="utf-8")
    assert "360px Phone Check" in text
    assert "preview_audio.mp3" in text
    _assert_inline_js_valid(text, tmp_path, "live_preview")


def test_sprite_prep_head_centroid_stability(tmp_path: Path) -> None:
    arr = np.zeros((100, 200, 4), dtype=np.uint8)
    arr[:, :, 1] = 255
    arr[:, :, 3] = 255
    arr[18:86, 36:56] = [190, 120, 95, 255]
    arr[18:86, 136:156] = [190, 120, 95, 255]
    arr[40:50, 112:136] = [190, 120, 95, 255]
    sheet = tmp_path / "sheet.png"
    out_dir = tmp_path / "poses"
    sprite_prep._write_rgba(sheet, arr)
    files = sprite_prep.process_sheet(sheet, out_dir, names=["idle", "point"], canvas_size=128)
    assert [f.name for f in files] == ["idle.png", "point.png"]
    m1 = sprite_prep._read_rgba(files[0])[:, :, 3] > 0
    m2 = sprite_prep._read_rgba(files[1])[:, :, 3] > 0
    # Corners must be transparent after chroma key
    assert not m1[0, 0] and not m2[0, 0]
    # Head centroids align despite asymmetric arm
    def head_cx(mask: np.ndarray) -> float:
        ys = np.where(mask.any(axis=1))[0]
        top = mask[ys[0] : ys[0] + max(1, (ys[-1] - ys[0]) // 4), :]
        return float(np.where(top)[1].mean())
    assert abs(head_cx(m1) - head_cx(m2)) <= 2.5


def test_audio_mix_preview_duration_and_loudnorm_true_peak(tmp_path: Path) -> None:
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("ffmpeg/ffprobe not available")
    # Create a 1.0s loud 440Hz test tone WAV
    sr = 48000
    t = np.linspace(0.0, 1.0, sr, endpoint=False)
    sig = (0.85 * np.sin(2.0 * np.pi * 440.0 * t) * 32767.0).astype("<i2")
    stereo = np.column_stack((sig, sig))
    vo_wav = tmp_path / "vo.wav"
    with wave.open(str(vo_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(stereo.tobytes())

    out_m4a = tmp_path / "preview.m4a"
    res = subprocess.run(
        [
            sys.executable,
            str(SCRIPTS_DIR / "audio_mix.py"),
            "mix",
            "--voice", str(vo_wav),
            "--duration", "2.0",
            "--loudnorm",
            "--out", str(out_m4a),
        ],
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, res.stderr
    assert out_m4a.is_file()

    # Check True Peak <= -1.0 dBFS via ebur128
    ebur = subprocess.run(
        ["ffmpeg", "-i", str(out_m4a), "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True,
        text=True,
    )
    m = re.search(r"Peak:\s*(-?[0-9.]+)\s*dBFS", ebur.stderr)
    assert m is not None, f"Could not parse true peak from:\n{ebur.stderr}"
    peak_dbfs = float(m.group(1))
    assert peak_dbfs <= -1.0, f"True peak overshot -1.0 dBFS: {peak_dbfs} dBFS"


def test_hardware_tier_classification() -> None:
    assert kinearc_cli.classify_hardware_tier(None)["tier"] == 0
    assert kinearc_cli.classify_hardware_tier(4.0)["tier"] == 0
    assert kinearc_cli.classify_hardware_tier(8.0)["tier"] == 1
    assert kinearc_cli.classify_hardware_tier(16.0)["tier"] == 2
    assert kinearc_cli.classify_hardware_tier(24.0)["tier"] == 3


def test_catalog_forge_scans_and_renders_html_and_md(tmp_path: Path) -> None:
    (tmp_path / "audio").mkdir()
    (tmp_path / "sprites").mkdir()
    (tmp_path / "audio" / "bgm.wav").write_bytes(b"RIFF0000")
    (tmp_path / "sprites" / "hero.png").write_bytes(b"\x89PNG")
    inv = catalog_forge.scan_catalog(tmp_path)
    assert len(inv["audio"]) == 1 and len(inv["sprites_images"]) == 1
    md = catalog_forge.render_catalog_markdown("brand", inv)
    html_doc = catalog_forge.render_catalog_html("brand", inv)
    assert "bgm.wav" in md and "hero.png" in md
    assert "<audio controls" in html_doc


def test_craft_camera_and_puppet_js_modules() -> None:
    node = shutil.which("node")
    if not node:
        pytest.skip("node not available")
    cam_js = (REPO_ROOT / "assets" / "craft" / "kinearc-camera.js").as_uri()
    pup_js = (REPO_ROOT / "assets" / "craft" / "kinearc-puppet.js").as_uri()
    check_script = f"""
import * as cam from {json.dumps(cam_js)};
import * as pup from {json.dumps(pup_js)};
const fakeCam = {{
  position: {{ set(x,y,z){{ this.x=x; this.y=y; this.z=z; }} }},
  lookAt(x,y,z){{ this.lx=x; this.ly=y; this.lz=z; }},
  fov: 45,
  updateProjectionMatrix(){{}},
}};
cam.applyCameraPreset(fakeCam, {{ preset: 'slowPushIn', fromPos: [0,1,5], toPos: [0,1,3], fromLook: [0,1,0], toLook: [0,1,0] }}, 0.5, 1.0);
if (!(fakeCam.position.z < 5 && fakeCam.position.z > 3)) throw new Error('camera push-in failed');
const mat = {{}};
cam.preventZFighting(mat);
if (!mat.polygonOffset) throw new Error('polygonOffset not set');

const env = [0.0, 0.0, 0.45, 0.85];
const silent = pup.evaluateTalkingPortrait(0.0, {{ envelope: env, fps: 1, emotionBeats: [{{ start: 0, emotion: 'neutral' }}, {{ start: 2, emotion: 'amused' }}] }});
const loud = pup.evaluateTalkingPortrait(3.0, {{ envelope: env, fps: 1, emotionBeats: [{{ start: 0, emotion: 'neutral' }}, {{ start: 2, emotion: 'amused' }}] }});
if (silent.mouthState !== 0 || silent.emotion !== 'neutral') throw new Error('silent portrait mismatch');
if (loud.mouthState < 2 || loud.emotion !== 'amused') throw new Error('loud portrait mismatch');
if (pup.selectSpriteFrame(['w1','w2'], 1.5, {{ velocity: 0, idleFrame: 'idle' }}) !== 'idle') throw new Error('idle gating failed');
console.log('OK');
"""
    res = subprocess.run([node, "--input-type=module", "-e", check_script], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    assert "OK" in res.stdout


def test_voice_engine_gemini_tts_rest_mock(tmp_path: Path) -> None:
    pcm = (np.zeros(2400, dtype="<i2")).tobytes()
    fake_resp_body = json.dumps({
        "candidates": [{
            "content": {
                "parts": [{
                    "inlineData": {
                        "mimeType": "audio/L16;codec=pcm;rate=24000",
                        "data": base64.b64encode(pcm).decode("ascii"),
                    }
                }]
            }
        }]
    }).encode("utf-8")

    captured: dict = {}

    class _FakeResp(io.BytesIO):
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False

    def _fake_urlopen(req, timeout=90):
        captured["url"] = req.full_url
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return _FakeResp(fake_resp_body)

    out_wav = tmp_path / "gemini_puck.wav"
    with mock.patch("urllib.request.urlopen", side_effect=_fake_urlopen):
        voice_engine._synthesize_gemini_tts(
            "Hello world from kinearc.",
            "Puck",
            out_wav,
            style="Calm conversational storytelling",
            api_key="test-dummy-key",
        )
    assert out_wav.is_file()
    assert captured["body"]["generationConfig"]["speechConfig"]["voiceConfig"]["prebuiltVoiceConfig"]["voiceName"] == "Puck"
    assert "Calm conversational storytelling" in captured["body"]["contents"][0]["parts"][0]["text"]
    with wave.open(str(out_wav), "rb") as wf:
        assert wf.getframerate() == 24000
        assert wf.getnchannels() == 1
        assert wf.getnframes() == 2400


def test_retention_audit_flags_repetitive_shot_framing(tmp_path: Path) -> None:
    import retention_audit  # noqa: E402
    tl = {
        "duration": 42.0,
        "beats": [
            {"id": "S01", "start": 0.0, "end": 10.0, "duration": 10.0, "room": "lounge", "camera_preset": "medium_front"},
            {"id": "S02", "start": 10.0, "end": 20.0, "duration": 10.0, "room": "lounge", "camera_preset": "medium_front"},
            {"id": "S03", "start": 20.0, "end": 31.0, "duration": 11.0, "room": "lounge", "camera_preset": "medium_front"},
            {"id": "S04", "start": 31.0, "end": 42.0, "duration": 11.0, "room": "lounge", "camera_preset": "medium_front"},
        ],
        "words": [],
        "captions": [],
    }
    tl_file = tmp_path / "timeline.json"
    tl_file.write_text(json.dumps(tl), encoding="utf-8")
    report = retention_audit.audit_timeline(tl_file, profile="human-explainer")
    codes = {i["code"] for i in report["issues"]}
    assert "REPETITIVE_SHOT_FRAMING" in codes
    assert "LOW_SHOT_VARIETY" in codes
