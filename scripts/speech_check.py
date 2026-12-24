#!/usr/bin/env python3
"""
speech_check.py: prove that the narration survived the final mix.

Transcribes the finished video and compares it with the script. Fails when a run of
words is gone, which happens when narration was cut or when music/SFX cover the voice.

  kinearc speech-check --video out/final.mp4 --script script.txt --lang en
  kinearc speech-check --selftest
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path


def words(text: str) -> list[str]:
    text = re.sub(r"<[^>]*>|[*_#]", " ", text)
    return [w for w in (re.sub(r"[^\w]", "", t).lower() for t in text.split()) if w]


def compare(script: list[str], heard: list[dict]) -> tuple[float, list[dict]]:
    """Return the share of script words matched and every run that has no counterpart in the audio."""
    asr = [("".join(words(w["word"])), float(w["start"])) for w in heard]
    asr = [w for w in asr if w[0]]
    matched, gaps = 0, []
    for tag, a0, a1, b0, b1 in difflib.SequenceMatcher(None, script, [w[0] for w in asr], autojunk=False).get_opcodes():
        if tag == "equal":
            matched += a1 - a0
        elif a1 - a0 > b1 - b0:
            near = asr[min(b0, len(asr) - 1)][1] if asr else 0.0
            gaps.append({"near_sec": round(near, 1), "missing": (a1 - a0) - (b1 - b0), "script": " ".join(script[a0:a1])})
    return matched / max(1, len(script)), gaps


def selftest() -> int:
    script = words("The door opened and the whole shelf came down at once.")
    heard = [{"word": w, "start": i * 0.3} for i, w in enumerate(script)]
    assert compare(script, heard) == (1.0, [])
    share, gaps = compare(script, heard[:4] + heard[8:])
    assert share < 0.7 and gaps[0]["missing"] == 4
    assert compare(script, [])[1][0]["missing"] == len(script)
    print("speech_check selftest ok")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Check that every scripted word is still audible in the final mix.")
    p.add_argument("--video")
    p.add_argument("--script")
    p.add_argument("--lang", default="en")
    p.add_argument("--model", default="small", help="faster-whisper model")
    p.add_argument("--max-run", type=int, default=2, help="Longest run of missing words that still passes")
    p.add_argument("--min-match", type=float, default=0.85, help="Lowest share of script words that must be recognised")
    p.add_argument("--selftest", action="store_true")
    a = p.parse_args(argv)
    if a.selftest:
        return selftest()
    if not (a.video and a.script):
        p.error("--video and --script are required")
    script = words(Path(a.script).read_text(encoding="utf-8-sig"))
    with tempfile.TemporaryDirectory() as tmp:
        wav, out = Path(tmp) / "mix.wav", Path(tmp) / "words.json"
        subprocess.run(["ffmpeg", "-nostdin", "-y", "-v", "error", "-i", a.video, "-vn", "-ar", "48000", "-ac", "2", str(wav)], check=True)
        subprocess.run([sys.executable, str(Path(__file__).with_name("voice_engine.py")), "align", "--audio", str(wav), "--out", str(out), "--lang", a.lang, "--model", a.model], check=True, stdout=subprocess.DEVNULL)
        heard = json.loads(out.read_text(encoding="utf-8"))["words"]
    share, gaps = compare(script, heard)
    bad = [g for g in gaps if g["missing"] > a.max_run]
    ok = not bad and share >= a.min_match
    print(json.dumps({"ok": ok, "matched": round(share, 3), "script_words": len(script), "gaps": bad or gaps[:5]}, ensure_ascii=False, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
