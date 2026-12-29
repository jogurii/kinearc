#!/usr/bin/env python3
"""
voice_engine.py — Free ElevenLabs-Alternative TTS & Word-Level Alignment Engine for kinearc.

Supports Indonesian (`id`) and English (`en`) narration with millisecond word timestamps (`words.json`):
  - Tier 0 (`edge`, default): `edge-tts` neural voices (0 VRAM, instant, native WordBoundary)
  - Tier 1 (`kokoro`, offline EN): `kokoro-onnx` 82M Apache-2.0 local narrator
  - Tier 2 (`voxcpm`, optional GPU voice clone, ID + EN): VoxCPM2 through the separate local-ai-forge skill
  - Tier 2 (`chatterbox`, older GPU voice clone, no Indonesian): shared `.venv_ai` under `gpu_slot.lock`
  - Universal Aligner (`align`): `faster-whisper` forced word timestamps for any TTS or human recording
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import wave
from pathlib import Path
from typing import Any

import numpy as np

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import ai_bridge  # noqa: E402
import local_ai_forge  # noqa: E402

SAMPLE_RATE = 48000


def voices_root() -> Path:
    env_dir = os.environ.get("KINEARC_VOICES_DIR")
    if env_dir:
        return Path(env_dir).resolve()
    return (Path.home() / ".kinearc" / "voices").resolve()


def _safe_profile_name(name: str) -> str:
    clean = re.sub(r"[^a-zA-Z0-9_-]+", "_", (name or "").strip()).strip("_")
    if not clean:
        raise ValueError(f"Invalid voice profile name: {name!r}")
    return clean


def save_voice_profile(
    name: str,
    *,
    engine: str = "auto",
    lang: str = "id",
    voice: str | None = None,
    ref_audio: str | Path | None = None,
    ref_text: str | None = None,
    rate: str = "-1%",
    pitch: str = "+0Hz",
    notes: str = "",
) -> dict[str, Any]:
    """Save a reusable named voice profile outside Git under ~/.kinearc/voices/<name>/ (or KINEARC_VOICES_DIR)."""
    slug = _safe_profile_name(name)
    clone_engine = "voxcpm" if local_ai_forge.find_tool() else "chatterbox"
    resolved_engine = (clone_engine if ref_audio else "edge") if engine == "auto" else engine
    prof_dir = voices_root() / slug
    prof_dir.mkdir(parents=True, exist_ok=True)

    stored_ref: str | None = None
    if ref_audio:
        src_ref = Path(ref_audio).resolve()
        if not src_ref.is_file():
            raise FileNotFoundError(f"Reference audio not found: {src_ref}")
        dst_ref = prof_dir / ("ref" + src_ref.suffix.lower())
        if src_ref != dst_ref:
            shutil.copy2(src_ref, dst_ref)
        stored_ref = dst_ref.name

    meta = {
        "name": slug,
        "engine": resolved_engine,
        "lang": lang,
        "voice": voice or ("id-male" if lang == "id" else "en-male"),
        "ref_audio": stored_ref,
        "ref_text": (ref_text or "").strip() or None,
        "rate": rate,
        "pitch": pitch,
        "notes": notes,
    }
    meta_path = prof_dir / "profile.json"
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return {"ok": True, "profile": meta, "path": str(meta_path)}


def save_voice_mood(
    name: str,
    mood: str,
    *,
    ref_audio: str | Path,
    ref_text: str | None = None,
) -> dict[str, Any]:
    """Attach an additional emotion/intonation reference clip (e.g. `hook`, `calm`, `serious`) to a saved voice profile."""
    slug = _safe_profile_name(name)
    mood_slug = _safe_profile_name(mood).lower()
    prof_dir = voices_root() / slug
    meta_path = prof_dir / "profile.json"
    if not meta_path.is_file():
        raise FileNotFoundError(f"Voice profile '{slug}' not found. Run `voice profile save --name {slug}` first.")
    src_ref = Path(ref_audio).resolve()
    if not src_ref.is_file():
        raise FileNotFoundError(f"Mood reference audio not found: {src_ref}")
    dst_ref = prof_dir / f"mood_{mood_slug}{src_ref.suffix.lower()}"
    if src_ref != dst_ref:
        shutil.copy2(src_ref, dst_ref)
    meta = json.loads(meta_path.read_text(encoding="utf-8-sig"))
    moods = dict(meta.get("moods") or {})
    moods[mood_slug] = {"ref_audio": dst_ref.name, "ref_text": (ref_text or "").strip() or None}
    meta["moods"] = moods
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return {"ok": True, "profile": slug, "mood": mood_slug, "ref_audio": str(dst_ref)}


def load_voice_profile(name: str, *, mood: str | None = None) -> dict[str, Any]:
    slug = _safe_profile_name(name)
    prof_dir = voices_root() / slug
    meta_path = prof_dir / "profile.json"
    if not meta_path.is_file():
        raise FileNotFoundError(f"Voice profile '{slug}' not found at {meta_path}")
    meta = json.loads(meta_path.read_text(encoding="utf-8-sig"))
    moods = meta.get("moods") or {}
    if mood and _safe_profile_name(mood).lower() in moods:
        m = moods[_safe_profile_name(mood).lower()]
        ref_rel = m.get("ref_audio")
        if m.get("ref_text"):
            meta["ref_text"] = m["ref_text"]
        meta["active_mood"] = _safe_profile_name(mood).lower()
    else:
        ref_rel = meta.get("ref_audio")
    if ref_rel:
        ref_p = Path(ref_rel)
        if not ref_p.is_absolute():
            ref_p = (prof_dir / ref_p).resolve()
        meta["ref_audio_path"] = str(ref_p)
    else:
        meta["ref_audio_path"] = None
    return meta


def list_voice_profiles() -> list[dict[str, Any]]:
    root = voices_root()
    if not root.is_dir():
        return []
    out: list[dict[str, Any]] = []
    for sub in sorted(root.iterdir()):
        mp = sub / "profile.json"
        if sub.is_dir() and mp.is_file():
            try:
                out.append(load_voice_profile(sub.name))
            except Exception:
                continue
    return out


def delete_voice_profile(name: str) -> dict[str, Any]:
    slug = _safe_profile_name(name)
    prof_dir = voices_root() / slug
    if not prof_dir.is_dir():
        raise FileNotFoundError(f"Voice profile '{slug}' does not exist.")
    shutil.rmtree(prof_dir)
    return {"ok": True, "deleted": slug}


def _char_to_viseme(ch: str) -> str:
    c = ch.lower()
    if c in "ao":
        return "aa"
    if c in "eiuy":
        return "ee"
    if c in "uw":
        return "oh"
    if c in "fv":
        return "fv"
    if c in "mbp":
        return "mbp"
    return "aa"


def extract_voice_envelope(
    wav_path: str | Path,
    *,
    words_json: str | Path | None = None,
    out_json: str | Path | None = None,
    fps: int = 60,
) -> dict[str, Any]:
    """
    Extract deterministic frame-accurate RMS loudness (`0..1`) and mouth viseme codes
    (`rest`, `aa`, `ee`, `oh`, `fv`, `mbp`) for 60fps character lip-sync driven by `seek(t)`.
    """
    wav_p = Path(wav_path).resolve()
    mono = _decode_to_48k_mono(wav_p)
    dur = float(len(mono)) / SAMPLE_RATE if mono.size else 0.0
    n_frames = max(1, int(round(dur * fps)))
    hop = SAMPLE_RATE / float(fps)

    rms_vals: list[float] = []
    for fi in range(n_frames):
        s0 = int(round(fi * hop))
        s1 = min(len(mono), max(s0 + 1, int(round((fi + 1) * hop))))
        seg = mono[s0:s1]
        rms = float(np.sqrt(np.mean(seg * seg))) if seg.size else 0.0
        rms_vals.append(rms)

    peak_rms = max(rms_vals) if rms_vals else 1e-6
    norm = max(peak_rms, 1e-5)
    amps = [round(min(1.0, (v / norm) ** 0.72), 3) for v in rms_vals]

    words: list[dict[str, Any]] = []
    if words_json and Path(words_json).is_file():
        wdata = json.loads(Path(words_json).read_text(encoding="utf-8-sig"))
        words = wdata.get("words", []) if isinstance(wdata, dict) else []

    visemes: list[str] = []
    for fi in range(n_frames):
        t = fi / float(fps)
        amp = amps[fi]
        if amp < 0.06:
            visemes.append("rest")
            continue
        vis = "aa" if amp > 0.42 else "ee"
        for w in words:
            ws = float(w.get("start", 0.0))
            we = float(w.get("end", ws + 0.05))
            if ws <= t <= we:
                letters = [c for c in str(w.get("word", "")) if c.isalpha()]
                if letters:
                    u = (t - ws) / max(1e-4, we - ws)
                    idx = min(len(letters) - 1, int(u * len(letters)))
                    vis = _char_to_viseme(letters[idx])
                break
        visemes.append(vis)

    payload = {
        "fps": int(fps),
        "duration": round(dur, 4),
        "frame_count": n_frames,
        "amp": amps,
        "viseme": visemes,
    }
    if out_json:
        out_p = Path(out_json).resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    return payload

VOICE_PRESETS: dict[str, dict[str, str]] = {
    "id-male": {"lang": "id", "edge": "id-ID-ArdiNeural", "kokoro": "am_adam"},
    "id-female": {"lang": "id", "edge": "id-ID-GadisNeural", "kokoro": "af_heart"},
    "en-male": {"lang": "en", "edge": "en-US-AndrewMultilingualNeural", "kokoro": "am_michael"},
    "en-female": {"lang": "en", "edge": "en-US-AvaMultilingualNeural", "kokoro": "af_heart"},
    "en-uk-male": {"lang": "en", "edge": "en-GB-RyanNeural", "kokoro": "bm_george"},
}


def resolve_voice_name(voice: str, engine: str = "edge") -> tuple[str, str]:
    """Return `(resolved_voice_id, language_code)` from a preset alias or raw voice name."""
    key = (voice or "id-male").strip()
    if key in VOICE_PRESETS:
        spec = VOICE_PRESETS[key]
        return spec.get(engine, spec["edge"]), spec["lang"]
    lang = "id" if key.lower().startswith("id-") or key.lower().startswith("id_") else "en"
    return key, lang


def parse_emphasis_tokens(text: str) -> tuple[str, set[str]]:
    """Strip `*keyword*` emphasis markers for clean TTS while capturing normalized emphasis words."""
    emphasized: set[str] = set()
    for match in re.finditer(r"\*([^*]+)\*", text):
        for tok in re.findall(r"[0-9A-Za-zÀ-ÿ]+", match.group(1)):
            emphasized.add(tok.lower())
    clean = re.sub(r"\*([^*]+)\*", r"\1", text)
    clean = re.sub(r"\s+", " ", clean).strip()
    return clean, emphasized


def _norm_token(word: str) -> str:
    return "".join(ch for ch in word.lower() if ch.isalnum())


def _decode_to_48k_mono(path: Path) -> np.ndarray:
    proc = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(path),
            "-f",
            "f32le",
            "-acodec",
            "pcm_f32le",
            "-ac",
            "1",
            "-ar",
            str(SAMPLE_RATE),
            "pipe:1",
        ],
        capture_output=True,
        check=True,
    )
    return np.frombuffer(proc.stdout, dtype="<f4").copy()


def _write_wav_48k_stereo(path: Path, mono: np.ndarray) -> float:
    path.parent.mkdir(parents=True, exist_ok=True)
    peak = float(np.max(np.abs(mono))) if mono.size else 0.0
    if peak > 0.96:
        mono = mono * (0.94 / peak)
    stereo = np.column_stack((mono, mono))
    pcm = (np.clip(stereo, -1.0, 1.0) * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())
    return float(len(mono)) / SAMPLE_RATE


def _trim_edges(mono: np.ndarray, threshold_db: float = -40.0, pad_sec: float = 0.045) -> tuple[np.ndarray, float]:
    """Trim leading and trailing silence cleanly, returning `(trimmed_audio, trimmed_head_sec)`."""
    if mono.size == 0:
        return mono, 0.0
    thresh = 10.0 ** (threshold_db / 20.0)
    active = np.where(np.abs(mono) >= thresh)[0]
    if active.size == 0:
        return mono, 0.0
    pad = int(round(pad_sec * SAMPLE_RATE))
    start_i = max(0, int(active[0]) - pad)
    end_i = min(len(mono), int(active[-1]) + pad)
    return mono[start_i:end_i], float(start_i) / SAMPLE_RATE


def _find_python_with(module_name: str) -> Path:
    for py_cand in (ai_bridge.find_tts_python(), ai_bridge.find_ai_python()):
        if py_cand:
            mods = ai_bridge.probe_venv_modules([module_name], python_exe=py_cand)
            if mods.get(module_name):
                return py_cand
    import importlib.util

    if importlib.util.find_spec(module_name) is not None:
        return Path(sys.executable)
    package = {"edge_tts": "edge-tts", "kokoro_onnx": "kokoro-onnx", "chatterbox": "chatterbox-tts", "faster_whisper": "faster-whisper"}.get(module_name, module_name)
    raise RuntimeError(f"This needs the `{package}` package. Install it with: pip install {package}")


def _synth_edge_single(
    text: str,
    voice_id: str,
    out_mp3: Path,
    *,
    rate: str = "+4%",
    pitch: str = "+0Hz",
) -> list[dict[str, Any]]:
    py = _find_python_with("edge_tts")
    worker = r"""
import asyncio, json, sys, edge_tts

text, voice, rate, pitch, out_mp3 = sys.argv[1:6]

async def run():
    comm = edge_tts.Communicate(text, voice=voice, rate=rate, pitch=pitch, boundary="WordBoundary")
    words = []
    with open(out_mp3, "wb") as f:
        async for chunk in comm.stream():
            ctype = chunk.get("type")
            if ctype == "audio":
                f.write(chunk["data"])
            elif ctype == "WordBoundary":
                start = float(chunk["offset"]) / 1e7
                dur = float(chunk["duration"]) / 1e7
                words.append({
                    "word": str(chunk.get("text", "")).strip(),
                    "start": round(start, 4),
                    "end": round(start + max(0.04, dur), 4),
                })
    print(json.dumps(words, ensure_ascii=False))

asyncio.run(run())
"""
    # The Edge service drops connections now and then; one drop must not lose a whole narration.
    for wait in (2, 5, None):
        res = subprocess.run(
            [str(py), "-c", worker, text, voice_id, rate, pitch, str(out_mp3)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=90,
            env=ai_bridge.ai_subprocess_env(),
        )
        if res.returncode == 0 and out_mp3.is_file():
            break
        if wait is None:
            raise RuntimeError(f"edge-tts failed 3 times (rc={res.returncode}): {res.stderr[-400:]}")
        time.sleep(wait)
    lines = [ln.strip() for ln in res.stdout.splitlines() if ln.strip()]
    if not lines:
        return []
    try:
        return json.loads(lines[-1])
    except json.JSONDecodeError:
        return []


def _estimate_word_timings(text: str, duration_sec: float) -> list[dict[str, Any]]:
    """Fallback proportional word-level timings when faster-whisper is unavailable or skipped."""
    toks = [t for t in re.split(r"\s+", (text or "").strip()) if t]
    if not toks or duration_sec <= 0.0:
        return []
    weights = [max(1, len(re.sub(r"[^\w]", "", t))) for t in toks]
    total_w = float(sum(weights))
    cursor = 0.0
    out: list[dict[str, Any]] = []
    for tok, w in zip(toks, weights):
        seg = max(0.05, duration_sec * (w / total_w))
        start = min(cursor, max(0.0, duration_sec - 0.04))
        end = min(duration_sec, start + seg)
        out.append({"word": tok, "start": round(start, 4), "end": round(end, 4)})
        cursor = end
    return out


def align_audio_faster_whisper(
    audio_path: str | Path,
    *,
    language: str | None = None,
    model_size: str = "small",
    device: str = "auto",
) -> dict[str, Any]:
    """Run `faster-whisper` word-level alignment inside `.venv_ai` (GPU if available, else CPU int8)."""
    py = _find_python_with("faster_whisper")
    audio_abs = Path(audio_path).resolve()
    if not audio_abs.is_file():
        raise FileNotFoundError(f"Audio file not found: {audio_abs}")

    worker = r"""
import json, sys
from faster_whisper import WhisperModel

audio_path, lang, model_size, req_dev = sys.argv[1:5]
lang_arg = None if lang in ("", "auto", "None") else lang

def _load(dev):
    compute = "int8_float16" if dev == "cuda" else "int8"
    return WhisperModel(model_size, device=dev, compute_type=compute)

model = None
used_dev = "cpu"
if req_dev in ("auto", "cuda"):
    try:
        model = _load("cuda")
        used_dev = "cuda"
    except Exception:
        model = _load("cpu")
        used_dev = "cpu"
else:
    model = _load("cpu")

segments, info = model.transcribe(audio_path, language=lang_arg, word_timestamps=True, vad_filter=False)
words = []
for seg in segments:
    for w in (seg.words or []):
        tok = (w.word or "").strip()
        if not tok:
            continue
        words.append({
            "word": tok,
            "start": round(float(w.start), 4),
            "end": round(float(w.end), 4),
        })

print(json.dumps({
    "language": info.language,
    "duration": round(float(info.duration), 4),
    "device": used_dev,
    "words": words,
}, ensure_ascii=False))
"""
    gpu = ai_bridge.detect_gpu()
    use_gpu = device == "cuda" or (device == "auto" and gpu["has_nvidia_gpu"] and gpu["free_vram_mb"] >= 2200)
    effective_dev = "cuda" if use_gpu else "cpu"
    cmd = [str(py), "-c", worker, str(audio_abs), language or "auto", model_size, effective_dev]
    if use_gpu:
        try:
            res = ai_bridge.run_isolated_gpu_job(cmd, min_free_vram_mb=2000, timeout_sec=240.0)
        except (TimeoutError, subprocess.TimeoutExpired, ai_bridge.InsufficientVramError):
            cmd[-1] = "cpu"
            res = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=240,
                env=ai_bridge.ai_subprocess_env(),
            )
    else:
        res = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=240,
            env=ai_bridge.ai_subprocess_env(),
        )
    if res.returncode != 0:
        raise RuntimeError(f"faster-whisper alignment failed (rc={res.returncode}): {res.stderr[-500:]}")
    lines = [ln.strip() for ln in res.stdout.splitlines() if ln.strip()]
    return json.loads(lines[-1])


def _synthesize_local_tier(
    engine: str,
    text: str,
    voice_id: str,
    out_wav: Path,
    *,
    ref_audio: str | None = None,
    lang: str = "en",
    speed: float = 1.0,
) -> None:
    """Invoke optional offline Tier 1 (`kokoro`) or Tier 2 (`chatterbox`) inside `.venv_ai`."""
    if engine == "kokoro":
        py = _find_python_with("kokoro_onnx")
        worker = r"""
import sys, soundfile as sf
from kokoro_onnx import Kokoro
text, voice, out_wav = sys.argv[1:4]
kokoro = Kokoro("kokoro-v1.0.onnx", "voices-v1.0.bin")
samples, sr = kokoro.create(text, voice=voice, speed=1.05, lang="en-us")
sf.write(out_wav, samples, sr)
"""
        res = subprocess.run(
            [str(py), "-c", worker, text, voice_id, str(out_wav)],
            capture_output=True,
            text=True,
            timeout=120,
            env=ai_bridge.ai_subprocess_env(),
        )
        if res.returncode != 0:
            raise RuntimeError(f"kokoro-onnx failed: {res.stderr[-400:]}")
        return

    if engine == "chatterbox":
        py = _find_python_with("chatterbox")
        worker = r"""
import sys, torch, torchaudio as ta, perth
if getattr(perth, "PerthImplicitWatermarker", None) is None:
    perth.PerthImplicitWatermarker = perth.DummyWatermarker
from chatterbox.mtl_tts import ChatterboxMultilingualTTS
text, ref_wav, lang, out_wav = sys.argv[1:5]
cb_lang = "ms" if lang == "id" else lang
dev = "cuda" if torch.cuda.is_available() else "cpu"
model = ChatterboxMultilingualTTS.from_pretrained(device=dev)
# Balanced cfg_weight (0.46) preserves crisp pronunciation without rushing
kwargs = {"language_id": cb_lang, "exaggeration": 0.42, "cfg_weight": 0.46}
if ref_wav:
    kwargs["audio_prompt_path"] = ref_wav
wav = model.generate(text, **kwargs)
ta.save(out_wav, wav.cpu(), model.sr)
"""
        res = ai_bridge.run_isolated_gpu_job(
            [str(py), "-c", worker, text, str(Path(ref_audio).resolve()) if ref_audio else "", lang, str(out_wav)],
            min_free_vram_mb=3800,
            timeout_sec=360.0,
        )
        if res.returncode != 0:
            raise RuntimeError(f"chatterbox failed: {res.stderr[-600:]}")
        if abs(float(speed) - 1.0) > 0.015:
            tmp_sp = out_wav.with_name(out_wav.stem + "_spd.wav")
            spd = max(0.78, min(1.20, float(speed)))
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-i", str(out_wav), "-af", f"atempo={spd:.3f}", str(tmp_sp)],
                check=True,
            )
            tmp_sp.replace(out_wav)
        return

    raise ValueError(f"Unsupported TTS engine: {engine!r}. Use edge, gemini, kokoro, voxcpm or chatterbox.")


def _synthesize_voxcpm(jobs: list[dict[str, Any]], out_dir: Path, where: str) -> None:
    """One local-ai-forge run for all beats, because loading the model takes longer than one beat."""
    names = [f"v{i:03d}" for i in range(len(jobs))]
    todo = [{"name": n, "kind": "voice", **{k: v for k, v in j.items() if k != "out" and v}} for n, j in zip(names, jobs)]
    local_ai_forge.run(todo, out_dir, where, ai_bridge.get_ai_paths()["lock"])
    for n, j in zip(names, jobs):
        shutil.move(out_dir / f"{n}_1.wav", j["out"])


GEMINI_TTS_DEFAULT_MODEL = "gemini-3.8-flash-tts"
GEMINI_TTS_VOICES = ("Puck", "Kore", "Charon", "Fenrir", "Aoede", "Zephyr", "Orus", "Leda")


def _resolve_gemini_api_key() -> str | None:
    """Read GEMINI_API_KEY from environment or ~/.kinearc/.env (never prints key)."""
    for env_key in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        val = (os.environ.get(env_key) or "").strip()
        if val:
            return val
    env_file = Path.home() / ".kinearc" / ".env"
    if env_file.is_file():
        for raw_line in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            if k.strip() in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
                val = v.strip().strip('"').strip("'")
                if val:
                    return val
    return None


def _gemini_voice(name: str | None) -> str:
    """A Gemini voice name stays as it is. Presets such as id-male become Puck."""
    return name if name and (name in GEMINI_TTS_VOICES or (name[0].isupper() and "-" not in name)) else "Puck"


def _synthesize_gemini_tts(
    text: str,
    voice_name: str,
    out_wav: Path,
    *,
    style: str | None = None,
    model: str = GEMINI_TTS_DEFAULT_MODEL,
    api_key: str | None = None,
) -> None:
    """Synthesize natural bilingual speech via Gemini TTS REST API (default: gemini-3.8-flash-tts) into a WAV file."""
    key = api_key or _resolve_gemini_api_key()
    if not key:
        raise RuntimeError(
            "GEMINI_API_KEY not found. Set GEMINI_API_KEY in environment or ~/.kinearc/.env to use `--engine gemini`."
        )
    resolved_voice = _gemini_voice(voice_name)
    if style and style.strip():
        # A style written into the prompt text gets read aloud, so it travels as speech metadata instead.
        audio_bytes = _gemini_styled_speech(text, style.strip(), resolved_voice, model, key)
        out_wav.parent.mkdir(parents=True, exist_ok=True)
        _write_gemini_audio(audio_bytes, out_wav, 24000)
        return
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = {
        "contents": [{"parts": [{"text": text}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "voiceConfig": {
                    "prebuiltVoiceConfig": {"voiceName": resolved_voice}
                }
            },
        },
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": key},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        err_detail = exc.read().decode("utf-8", errors="replace")[:400]
        raise RuntimeError(f"Gemini TTS HTTP {exc.code}: {err_detail}") from exc

    inline = None
    for cand in payload.get("candidates") or []:
        for part in (cand.get("content") or {}).get("parts") or []:
            if isinstance(part.get("inlineData"), dict) and part["inlineData"].get("data"):
                inline = part["inlineData"]
                break
        if inline:
            break
    if not inline:
        raise RuntimeError("Gemini TTS response contained no inline audio data.")

    audio_bytes = base64.b64decode(inline["data"])
    mime = str(inline.get("mimeType") or "audio/L16;codec=pcm;rate=24000").lower()
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    sr_match = re.search(r"rate=(\d+)", mime)
    _write_gemini_audio(audio_bytes, out_wav, int(sr_match.group(1)) if sr_match else 24000)


def _gemini_styled_speech(text: str, style: str, voice: str, model: str, key: str) -> bytes:
    """Request speech with the delivery style sent apart from the spoken text."""
    body = {
        "model": model,
        "input": [{"type": "user_input", "content": [
            {"type": "text", "text": text, "annotations": [{"type": "speech_metadata", "style": style}]}
        ]}],
        "response_format": {"type": "audio"},
        "generation_config": {"speech_config": [{"voice": voice}]},
    }
    req = urllib.request.Request(
        "https://generativelanguage.googleapis.com/v1beta/interactions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": key},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=110) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"Gemini TTS HTTP {exc.code}: {exc.read().decode('utf-8', errors='replace')[:400]}") from exc
    clips = [c["data"] for step in payload.get("steps") or [] for c in step.get("content") or [] if c.get("type") == "audio" and c.get("data")]
    if len(clips) != 1:
        raise RuntimeError(f"Gemini TTS returned {len(clips)} audio clips, expected 1.")
    return base64.b64decode(clips[0])


def _write_gemini_audio(audio_bytes: bytes, out_wav: Path, sample_rate: int) -> None:
    if audio_bytes[:4] == b"RIFF":
        out_wav.write_bytes(audio_bytes)
        return
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(audio_bytes)


def synthesize_beats(
    beats: list[dict[str, Any]],
    out_wav: str | Path,
    out_words_json: str | Path,
    *,
    voice: str = "id-male",
    engine: str = "edge",
    rate: str = "+6%",
    pitch: str = "+0Hz",
    gap_sec: float = 0.12,
    tail_pad_sec: float = 0.25,
    force_whisper_align: bool = False,
    whisper_model: str = "small",
    ref_audio: str | None = None,
    ref_text: str | None = None,
    speed: float | None = None,
    style: str | None = None,
    gemini_model: str = GEMINI_TTS_DEFAULT_MODEL,
    where: str = "pc",
) -> dict[str, Any]:
    """
    Synthesize a list of storyboard beats into one tightened 48 kHz stereo WAV and
    one synchronized `words.json` timeline with exact beat boundaries and emphasis flags.
    Supports named profiles via `voice="profile:<name>"` or `voice="profile:<name>:<mood>"`,
    plus per-beat `voice_mood` (e.g. `hook`, `calm`, `serious`) and `speed` overrides.
    """
    active_profile_name: str | None = None
    if isinstance(voice, str) and voice.strip().lower().startswith("profile:"):
        parts = [p.strip() for p in voice.split(":")]
        active_profile_name = parts[1] if len(parts) > 1 else ""
        default_mood = parts[2] if len(parts) > 2 and parts[2] else None
        prof = load_voice_profile(active_profile_name, mood=default_mood)
        engine = str(prof.get("engine") or engine)
        voice = str(prof.get("voice") or ("id-male" if prof.get("lang") == "id" else "en-male"))
        if not ref_audio:
            ref_audio, ref_text = prof.get("ref_audio_path"), prof.get("ref_text")
        rate = str(prof.get("rate") or rate)
        pitch = str(prof.get("pitch") or pitch)
    voice_id, lang = resolve_voice_name(voice, engine=engine)
    out_wav_p = Path(out_wav).resolve()
    out_words_p = Path(out_words_json).resolve()
    out_wav_p.parent.mkdir(parents=True, exist_ok=True)
    out_words_p.parent.mkdir(parents=True, exist_ok=True)

    segments_audio: list[np.ndarray] = []
    beat_records: list[dict[str, Any]] = []
    all_words: list[dict[str, Any]] = []
    cursor_sec = 0.0
    gap_samples = int(round(max(0.0, gap_sec) * SAMPLE_RATE))

    with tempfile.TemporaryDirectory(prefix="kinearc_voice_") as tmp_str:
        tmp_dir = Path(tmp_str)
        voxcpm_jobs: list[dict[str, Any]] = []
        for idx, beat in enumerate(beats if engine == "voxcpm" else []):
            text = parse_emphasis_tokens(str(beat.get("narration") or beat.get("text") or "").strip())[0]
            if not text:
                continue
            clip, clip_text = ref_audio, ref_text
            if active_profile_name and beat.get("voice_mood"):
                mprof = load_voice_profile(active_profile_name, mood=str(beat["voice_mood"]))
                clip, clip_text = mprof.get("ref_audio_path") or clip, mprof.get("ref_text")
            # The model follows either the clip's transcript (closest copy) or a style, never both.
            beat_style = str(beat.get("voice_style") or style or "").strip()
            voxcpm_jobs.append({"prompt": text, "voice": str(Path(clip).resolve()) if clip else None, "style": beat_style,
                                "voice_text": clip_text if clip and not beat_style else None, "out": tmp_dir / f"voxcpm_{idx:02d}.wav"})
        if voxcpm_jobs:
            _synthesize_voxcpm(voxcpm_jobs, tmp_dir / "voxcpm", where)
        for idx, beat in enumerate(beats):
            beat_id = str(beat.get("id") or f"beat_{idx + 1:02d}")
            raw_text = str(beat.get("narration") or beat.get("text") or "").strip()
            if not raw_text:
                continue
            clean_text, emph_set = parse_emphasis_tokens(raw_text)
            raw_file = tmp_dir / f"{idx:02d}_{beat_id}.{'mp3' if engine == 'edge' else 'wav'}"

            beat_ref_audio = ref_audio
            if active_profile_name and beat.get("voice_mood"):
                mprof = load_voice_profile(active_profile_name, mood=str(beat["voice_mood"]))
                beat_ref_audio = mprof.get("ref_audio_path") or beat_ref_audio

            beat_rate = str(beat.get("rate") or rate)
            beat_pitch = str(beat.get("pitch") or pitch)
            beat_speed = float(beat["speed"]) if beat.get("speed") is not None else (float(speed) if speed is not None else 1.0)

            beat_words: list[dict[str, Any]] = []
            if engine == "edge":
                beat_words = _synth_edge_single(clean_text, voice_id, raw_file, rate=beat_rate, pitch=beat_pitch)
            elif engine == "gemini":
                beat_style = str(beat.get("voice_style") or style or "").strip() or None
                _synthesize_gemini_tts(
                    clean_text,
                    voice if engine == "gemini" else voice_id,
                    raw_file,
                    style=beat_style,
                    model=gemini_model,
                )
            elif engine == "voxcpm":
                raw_file = tmp_dir / f"voxcpm_{idx:02d}.wav"
            else:
                _synthesize_local_tier(
                    engine,
                    clean_text,
                    voice_id,
                    raw_file,
                    ref_audio=beat_ref_audio,
                    lang=lang,
                    speed=beat_speed,
                )

            mono = _decode_to_48k_mono(raw_file)
            trimmed, head_cut = _trim_edges(mono, threshold_db=-38.0, pad_sec=0.04)
            beat_dur = float(len(trimmed)) / SAMPLE_RATE
            beat_start = cursor_sec
            beat_end = beat_start + beat_dur

            need_align = force_whisper_align or (len(beat_words) == 0)
            if need_align:
                if whisper_model in ("none", "off", "skip"):
                    beat_words = _estimate_word_timings(clean_text, beat_dur)
                    head_cut = 0.0
                else:
                    beat_wav = tmp_dir / f"{idx:02d}_{beat_id}_trimmed.wav"
                    _write_wav_48k_stereo(beat_wav, trimmed)
                    try:
                        aligned = align_audio_faster_whisper(beat_wav, language=lang, model_size=whisper_model)
                        beat_words = aligned.get("words", []) or _estimate_word_timings(clean_text, beat_dur)
                    except Exception:
                        beat_words = _estimate_word_timings(clean_text, beat_dur)
                    head_cut = 0.0

            # Map beat-local words onto the global master clock
            for w in beat_words:
                tok = str(w.get("word", "")).strip()
                if not tok:
                    continue
                ws = max(0.0, float(w["start"]) - head_cut)
                we = max(ws + 0.04, float(w["end"]) - head_cut)
                ws = min(ws, max(0.0, beat_dur - 0.04))
                we = min(we, beat_dur)
                all_words.append(
                    {
                        "word": tok,
                        "start": round(beat_start + ws, 4),
                        "end": round(beat_start + we, 4),
                        "beat_id": beat_id,
                        "emphasis": _norm_token(tok) in emph_set,
                    }
                )

            beat_records.append(
                {
                    "id": beat_id,
                    "start": round(beat_start, 4),
                    "end": round(beat_end, 4),
                    "duration": round(beat_dur, 4),
                    "text": clean_text,
                    "raw_text": raw_text,
                }
            )
            segments_audio.append(trimmed)
            cursor_sec = beat_end
            if idx < len(beats) - 1 and gap_samples > 0:
                segments_audio.append(np.zeros(gap_samples, dtype=np.float32))
                cursor_sec += float(gap_samples) / SAMPLE_RATE

    if tail_pad_sec > 0:
        segments_audio.append(np.zeros(int(round(tail_pad_sec * SAMPLE_RATE)), dtype=np.float32))

    full_mono = np.concatenate(segments_audio) if segments_audio else np.zeros(SAMPLE_RATE, dtype=np.float32)
    total_dur = _write_wav_48k_stereo(out_wav_p, full_mono)

    # Extend last beat end to cover tail pad cleanly so project duration matches WAV duration
    if beat_records:
        beat_records[-1]["end"] = round(total_dur, 4)
        beat_records[-1]["duration"] = round(total_dur - beat_records[-1]["start"], 4)

    used_voice = _gemini_voice(voice) if engine == "gemini" else voice_id
    if engine in ("voxcpm", "chatterbox"):
        used_voice = f"profile:{active_profile_name}" if active_profile_name else Path(ref_audio).name if ref_audio else style or "designed"
    payload = {
        "language": lang,
        "engine": engine,
        "voice": used_voice,
        "duration": round(total_dur, 4),
        "beats": beat_records,
        "words": all_words,
    }
    out_words_p.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return {
        "ok": True,
        "voice_wav": str(out_wav_p),
        "words_json": str(out_words_p),
        "duration": round(total_dur, 4),
        "language": lang,
        "engine": engine,
        "voice": used_voice,
        "beat_count": len(beat_records),
        "word_count": len(all_words),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="voice_engine.py",
        description="kinearc free ElevenLabs-alternative TTS & word-level alignment engine (ID + EN).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_sp = sub.add_parser("speak", help="Synthesize text or storyboard.json beats to WAV + words.json.")
    src = p_sp.add_mutually_exclusive_group(required=True)
    src.add_argument("--text", help="Single narration text string (supports *emphasis* words)")
    src.add_argument("--storyboard", help="Path to storyboard.json containing a `beats` array")
    p_sp.add_argument("--out", required=True, help="Output 48 kHz stereo WAV path")
    p_sp.add_argument("--words-out", help="Output words.json path (defaults to <out_stem>_words.json)")
    p_sp.add_argument("--voice", default="id-male", help="Preset (id-male, id-female, en-male, en-female, en-uk-male), Gemini voice (Puck, Kore, ...), or raw voice ID")
    p_sp.add_argument("--engine", choices=("edge", "gemini", "kokoro", "voxcpm", "chatterbox"), default="edge")
    p_sp.add_argument("--where", choices=("pc", "colab"), default="pc", help="Where voxcpm runs (local-ai-forge)")
    p_sp.add_argument("--style", default=None, help="Optional delivery/expression guidance for gemini and voxcpm (e.g. 'Calm conversational tone')")
    p_sp.add_argument("--gemini-model", default=GEMINI_TTS_DEFAULT_MODEL, help=f"Gemini TTS model ID (default: {GEMINI_TTS_DEFAULT_MODEL})")
    p_sp.add_argument("--rate", default="+6%", help="Edge-TTS speech rate adjustment (e.g. +6%%, +0%%)")
    p_sp.add_argument("--pitch", default="+0Hz", help="Edge-TTS pitch adjustment (e.g. -2Hz, +0Hz)")
    p_sp.add_argument("--gap", type=float, default=0.12, help="Pause seconds between storyboard beats")
    p_sp.add_argument("--tail-pad", type=float, default=0.25, help="Trailing pad seconds at end")
    p_sp.add_argument("--whisper-align", action="store_true", help="Force faster-whisper word alignment")
    p_sp.add_argument("--whisper-model", default="small", help="faster-whisper model size (tiny/base/small/medium)")
    p_sp.add_argument("--ref-audio", help="Reference WAV clip (5-8s raw, un-denoised) for optional voice cloning (voxcpm, chatterbox)")
    p_sp.add_argument("--ref-text", help="Exact words of --ref-audio; gives voxcpm the closest copy")
    p_sp.add_argument("--speed", type=float, default=None, help="Speaking speed (chatterbox only, default 1.0)")

    p_al = sub.add_parser("align", help="Align any WAV/MP3 voiceover to millisecond words.json via faster-whisper.")
    p_al.add_argument("--audio", required=True, help="Input audio path")
    p_al.add_argument("--out", required=True, help="Output words.json path")
    p_al.add_argument("--lang", default="auto", help="Language code (`id`, `en`, or `auto`)")
    p_al.add_argument("--model", default="small", help="faster-whisper model size")
    p_al.add_argument("--device", choices=("auto", "cuda", "cpu"), default="auto")

    sub.add_parser("presets", help="List built-in Indonesian & English voice presets.")

    p_prof = sub.add_parser("profile", help="Manage reusable named voice clone / narrator profiles (~/.kinearc/voices/).")
    psub = p_prof.add_subparsers(dest="profile_cmd", required=True)
    p_ps = psub.add_parser("save", help="Save a named voice profile outside Git under ~/.kinearc/voices/<name>/.")
    p_ps.add_argument("--name", required=True, help="Profile slug (e.g. host_id, narrator_en)")
    p_ps.add_argument("--engine", choices=("auto", "edge", "gemini", "kokoro", "voxcpm", "chatterbox"), default="auto", help="Engine (auto with --ref-audio -> voxcpm when local-ai-forge is installed, else chatterbox; otherwise edge)")
    p_ps.add_argument("--lang", choices=("id", "en"), default="id")
    p_ps.add_argument("--voice", help="Preset or voice ID fallback")
    p_ps.add_argument("--ref-audio", help="5-8s raw (un-denoised) reference WAV/MP3 clip for voice cloning")
    p_ps.add_argument("--ref-text", help="Transcript stored with the reference clip")
    p_ps.add_argument("--rate", default="-1%")
    p_ps.add_argument("--pitch", default="+0Hz")
    p_ps.add_argument("--notes", default="")
    psub.add_parser("list", help="List all saved named voice profiles.")
    p_pd = psub.add_parser("delete", help="Delete a saved voice profile.")
    p_pd.add_argument("--name", required=True)
    p_pm = psub.add_parser("add-mood", help="Add an emotion/intonation reference clip (e.g. hook, calm, serious) to an existing profile.")
    p_pm.add_argument("--name", required=True, help="Existing profile name")
    p_pm.add_argument("--mood", required=True, help="Mood slug (e.g. hook, calm, serious, excited)")
    p_pm.add_argument("--ref-audio", required=True, help="6-10s WAV/MP3 clip spoken in that mood")
    p_pm.add_argument("--ref-text", help="Transcript stored with that mood clip")

    p_env = sub.add_parser("envelope", help="Extract 60fps lip-sync amplitude & viseme JSON from voice WAV.")
    p_env.add_argument("--audio", required=True, help="Input voice WAV/MP3 path")
    p_env.add_argument("--words", help="Optional words.json for character-informed visemes")
    p_env.add_argument("--out", required=True, help="Output voice_envelope.json path")
    p_env.add_argument("--fps", type=int, default=60)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "presets":
        print(json.dumps(VOICE_PRESETS, indent=2))
        return 0
    if args.command == "profile":
        if args.profile_cmd == "list":
            print(json.dumps({"profiles": list_voice_profiles()}, indent=2, ensure_ascii=False))
            return 0
        if args.profile_cmd == "save":
            res = save_voice_profile(
                args.name,
                engine=args.engine,
                lang=args.lang,
                voice=args.voice,
                ref_audio=args.ref_audio,
                ref_text=args.ref_text,
                rate=args.rate,
                pitch=args.pitch,
                notes=args.notes,
            )
            print(json.dumps(res, indent=2, ensure_ascii=False))
            return 0
        if args.profile_cmd == "delete":
            print(json.dumps(delete_voice_profile(args.name), indent=2))
            return 0
        if args.profile_cmd == "add-mood":
            print(json.dumps(save_voice_mood(args.name, args.mood, ref_audio=args.ref_audio, ref_text=args.ref_text), indent=2, ensure_ascii=False))
            return 0
    if args.command == "envelope":
        res = extract_voice_envelope(args.audio, words_json=args.words, out_json=args.out, fps=args.fps)
        print(json.dumps({"ok": True, "out": str(Path(args.out).resolve()), "frame_count": res["frame_count"], "fps": res["fps"]}, indent=2))
        return 0
    if args.command == "align":
        aligned = align_audio_faster_whisper(args.audio, language=args.lang, model_size=args.model, device=args.device)
        out_p = Path(args.out).resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(aligned, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps({"ok": True, "out": str(out_p), "word_count": len(aligned.get("words", [])), "language": aligned.get("language")}, indent=2))
        return 0
    if args.command == "speak":
        if args.storyboard:
            sb = json.loads(Path(args.storyboard).read_text(encoding="utf-8"))
            beats = sb.get("beats", [])
            voice = args.voice or sb.get("voice") or "id-male"
        else:
            beats = [{"id": "main", "narration": args.text}]
            voice = args.voice
        words_out = args.words_out or str(Path(args.out).with_name(Path(args.out).stem + "_words.json"))
        res = synthesize_beats(
            beats,
            args.out,
            words_out,
            voice=voice,
            engine=args.engine,
            rate=args.rate,
            pitch=args.pitch,
            gap_sec=args.gap,
            tail_pad_sec=args.tail_pad,
            force_whisper_align=args.whisper_align,
            whisper_model=args.whisper_model,
            ref_audio=args.ref_audio,
            ref_text=args.ref_text,
            speed=args.speed,
            style=args.style,
            gemini_model=args.gemini_model,
            where=args.where,
        )
        print(json.dumps(res, indent=2))
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
