import base64
import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import speech_check
import voice_engine

SCRIPT = speech_check.words("The door opened and the whole shelf came down at once.")


def heard(words):
    return [{"word": w, "start": i * 0.3} for i, w in enumerate(words)]


def test_complete_narration_has_no_gaps():
    assert speech_check.compare(SCRIPT, heard(SCRIPT)) == (1.0, [])


def test_missing_run_is_reported():
    share, gaps = speech_check.compare(SCRIPT, heard(SCRIPT[:4] + SCRIPT[8:]))
    assert share < 0.7
    assert gaps[0]["missing"] == 4


def test_gemini_style_stays_out_of_spoken_text(monkeypatch, tmp_path):
    sent = {}

    def fake_urlopen(req, timeout=0):
        sent["body"] = json.loads(req.data)
        clip = base64.b64encode(b"\0\1" * 2400).decode()
        return io.BytesIO(json.dumps({"steps": [{"content": [{"type": "audio", "data": clip}]}]}).encode())

    monkeypatch.setattr(voice_engine.urllib.request, "urlopen", fake_urlopen)
    out = tmp_path / "voice.wav"
    voice_engine._synthesize_gemini_tts("Hello there.", "Puck", out, style="calm", api_key="x")
    part = sent["body"]["input"][0]["content"][0]
    assert part["text"] == "Hello there."
    assert part["annotations"] == [{"type": "speech_metadata", "style": "calm"}]
    assert out.stat().st_size > 4800
