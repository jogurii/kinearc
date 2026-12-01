#!/usr/bin/env python3
"""
sfx_suite.py — Complete Sound Design, Local AI Batch Generation, Layering, Library & Audition Suite for kinearc.

Ported cleanly from the tiered audio pipeline with zero external game-engine dependencies:
  - `batch`:     Generates multi-take SFX via Tier-2 Stable Audio Open 1.0 (1 model load in shared `.venv_ai`
                 under `gpu_slot.lock`) or Tier-1 procedural synth, auto-cleans & flags silent/clipped takes,
                 writes `batch_report.json` + interactive Keep/Maybe/No `index.html`.
  - `layer`:     Stacks file layers (gain, offset, pitch, trim, reverse, HP/LP) + synth `thump` & `click`
                 transients + `drive` saturation -> loudness-matched 44.1 kHz WAV.
  - `board`:     Builds per-moment loudness-matched audition boards (takes + blend recipes + licences).
  - `library`:   Indexes & searches local CC0 / Sonniss / field-recording packs and exports cleaned previews.
  - `reference`: Extracts onset events, spectral balance, and audition snippets from any reference clip.
  - `clean`:     Trims silence, caps length by `kind`, applies fades, and peak-normalizes to -1 dBFS.
  - `audition`:  Builds an interactive Keep/Maybe/No + notes HTML listening page for any audio folder.

Feed the owner-picked WAVs straight into `kinearc audio mix --loudnorm` for final video mastering.
"""

from __future__ import annotations

import argparse
import html
import json
import math
import re
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from typing import Any

import numpy as np

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import ai_bridge  # noqa: E402

SR = 44100
LOUD_TARGET_DB = -9.0
SILENT_RMS_DB = -45.0
TARGET_PEAK_DB = -1.0
AUDIO_EXT = {".wav", ".flac", ".ogg", ".mp3", ".aif", ".aiff", ".m4a"}
INDEX_NAME = "_kinearc_sfx_index.json"
KIND_MAX_S: dict[str, float] = {
    "ui": 0.40,
    "hit": 0.90,
    "impact": 1.20,
    "whoosh": 1.10,
    "riser": 2.80,
    "foley": 2.20,
    "jingle": 2.80,
    "ambience": 30.0,
    "music": 600.0,
    "other": 3.50,
}


def _db(x: float) -> float:
    return float(20.0 * math.log10(max(float(x), 1e-9)))


def _slug(s: str, n: int = 60) -> str:
    return re.sub(r"\s+", "_", re.sub(r"[^A-Za-z0-9 ._-]+", "", s)).strip("._")[:n]


def _safe_name(s: str, n: int = 64) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^A-Za-z0-9 ._-]+", "", s))[:n].strip(" .")


def read_mono(path: Path, target_sr: int = SR) -> np.ndarray:
    """Decode any ffmpeg-supported audio file into float64 mono at `target_sr`."""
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
            str(target_sr),
            "pipe:1",
        ],
        capture_output=True,
        check=True,
    )
    return np.frombuffer(proc.stdout, dtype="<f4").astype(np.float64)


def write_wav_mono(path: Path, a: np.ndarray, sr: int = SR) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = np.clip(a * 32767.0, -32768, 32767).astype("<i2")
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def quality_flags(a: np.ndarray, sr: int = SR) -> dict[str, Any]:
    peak = float(np.abs(a).max()) if a.size else 0.0
    rms = float(np.sqrt(np.mean(a * a))) if a.size else 0.0
    flags: list[str] = []
    if _db(rms) < SILENT_RMS_DB:
        flags.append("silent")
    clipped = int((np.abs(a) > 0.999).sum())
    if clipped > 3:
        flags.append("clipped")
    if a.size < int(0.03 * sr):
        flags.append("too_short")
    return {
        "peak_db": round(_db(peak), 1),
        "rms_db": round(_db(rms), 1),
        "clipped_samples": clipped,
        "dur_s": round(a.size / float(sr), 3),
        "flags": flags,
    }


def clean_signal(
    a: np.ndarray,
    sr: int = SR,
    kind: str = "other",
    gate_db: float = -40.0,
    fade_in_s: float = 0.003,
    fade_out_s: float = 0.04,
) -> np.ndarray:
    """Remove DC offset, trim silence, cap duration by kind, apply fades, and peak-normalize to -1 dBFS."""
    if a.size == 0:
        return a
    a = a - float(np.mean(a))
    peak = float(np.abs(a).max())
    if peak <= 0.0:
        return a

    if kind not in ("ambience", "music"):
        win = max(1, int(0.005 * sr))
        env = np.convolve(np.abs(a), np.ones(win) / win, mode="same")
        on = np.where(env > peak * (10.0 ** (gate_db / 20.0)))[0]
        if on.size:
            s0 = max(0, int(on[0]) - int(0.002 * sr))
            s1 = min(a.size, int(on[-1]) + int(0.025 * sr))
            a = a[s0:s1]

    cap = int(KIND_MAX_S.get(kind, KIND_MAX_S["other"]) * sr)
    if a.size > cap:
        a = a[:cap].copy()
        fade_out_s = max(fade_out_s, min(0.14, 0.25 * cap / sr))
    else:
        a = a.copy()

    fi = min(a.size, int(fade_in_s * sr))
    fo = min(a.size, int(fade_out_s * sr))
    if fi > 1:
        a[:fi] *= np.linspace(0.0, 1.0, fi)
    if fo > 1:
        a[-fo:] *= np.linspace(1.0, 0.0, fo) ** 2
    peak2 = float(np.abs(a).max())
    if peak2 > 0:
        a = a * ((10.0 ** (TARGET_PEAK_DB / 20.0)) / peak2)
    return a


def clean_wav_file(src: Path, dst: Path | None = None, kind: str = "other") -> dict[str, Any]:
    a = read_mono(src, SR)
    raw = quality_flags(a, SR)
    out = clean_signal(a, SR, kind) if "silent" not in raw["flags"] else a
    write_wav_mono(dst or src, out, SR)
    raw["clean_dur_s"] = round(out.size / float(SR), 3)
    return raw


def loudness_match(a: np.ndarray, target_db: float = LOUD_TARGET_DB, max_push_db: float = 6.0) -> np.ndarray:
    """Match loudest 50 ms RMS window to target_db with soft-knee limiting so audition takes compare fairly."""
    ceil = 10.0 ** (-1.0 / 20.0)
    win = max(1, min(a.size, int(0.05 * SR)))
    rms = float(np.sqrt(np.convolve(a * a, np.ones(win) / win, mode="valid").max() + 1e-12))
    peak = float(np.abs(a).max()) + 1e-12
    gain = min((10.0 ** (target_db / 20.0)) / rms, (ceil / peak) * (10.0 ** (max_push_db / 20.0)))
    out = a * gain
    knee = 0.5 * ceil
    over = np.abs(out) > knee
    if over.any():
        s = np.sign(out[over])
        out[over] = s * (knee + (ceil - knee) * np.tanh((np.abs(out[over]) - knee) / (ceil - knee)))
    return out


def _fft_filter(a: np.ndarray, hp_hz: float | None = None, lp_hz: float | None = None) -> np.ndarray:
    if a.size < 16 or (not hp_hz and not lp_hz):
        return a
    freqs = np.fft.rfftfreq(a.size, d=1.0 / SR)
    spec = np.fft.rfft(a)
    mask = np.ones_like(freqs, dtype=np.float64)
    if hp_hz and hp_hz > 10.0:
        mask *= 1.0 / (1.0 + (float(hp_hz) / np.maximum(freqs, 1e-3)) ** 4)
    if lp_hz and lp_hz < SR * 0.49:
        mask *= 1.0 / (1.0 + (freqs / float(lp_hz)) ** 4)
    return np.fft.irfft(spec * mask, n=a.size)


def _pitch_resample(a: np.ndarray, factor: float) -> np.ndarray:
    if a.size < 4 or abs(factor - 1.0) < 1e-3:
        return a
    n = max(4, int(round(a.size / factor)))
    return np.interp(np.linspace(0.0, a.size - 1, n), np.arange(a.size), a)


def _synth_layer(layer: dict[str, Any], seed: int) -> np.ndarray:
    kind = str(layer["synth"]).lower()
    len_ms = float(layer.get("len_ms", 120))
    n = max(64, int(SR * len_ms / 1000.0))
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(seed)

    if kind == "thump":
        f0 = float(layer.get("freq", 68.0))
        freqs = np.linspace(f0 * 2.0, f0 * 0.75, n)
        return np.sin(2.0 * math.pi * np.cumsum(freqs) / SR) * np.exp(-t * (6500.0 / max(40.0, len_ms)))
    if kind == "click":
        noise = _fft_filter(rng.standard_normal(n), hp_hz=2200.0, lp_hz=9500.0)
        return (noise / (np.abs(noise).max() + 1e-9)) * np.exp(-t * 360.0)
    if kind == "metallic":
        f0 = float(layer.get("freq", 760.0))
        sig = (
            0.5 * np.sin(2.0 * math.pi * f0 * t) * np.exp(-t * 14.0)
            + 0.35 * np.sin(2.0 * math.pi * f0 * 2.13 * t) * np.exp(-t * 19.0)
            + 0.25 * np.sin(2.0 * math.pi * f0 * 3.47 * t) * np.exp(-t * 25.0)
        )
        return sig / (np.abs(sig).max() + 1e-9)
    if kind == "whoosh":
        noise = _fft_filter(rng.standard_normal(n), hp_hz=260.0, lp_hz=4200.0)
        env = np.sin(np.linspace(0.0, math.pi, n)) ** 1.6
        return (noise / (np.abs(noise).max() + 1e-9)) * env
    raise ValueError(f"Unknown synth layer {kind!r} (expected thump, click, metallic, whoosh)")


def render_layer_recipe(recipe: dict[str, Any], out_path: Path, base: Path = Path(".")) -> dict[str, Any]:
    parts: list[tuple[int, np.ndarray]] = []
    for i, layer in enumerate(recipe.get("layers") or []):
        if "synth" in layer:
            x = _synth_layer(layer, i + 17)
        else:
            fp = Path(layer["file"])
            if not fp.is_absolute():
                fp = (base / fp).resolve()
            x = read_mono(fp, SR)
            s0 = int(SR * float(layer.get("start_ms", 0)) / 1000.0)
            if layer.get("len_ms"):
                x = x[s0 : s0 + int(SR * float(layer["len_ms"]) / 1000.0)]
            else:
                x = x[s0:]
            if layer.get("reverse"):
                x = x[::-1].copy()
            x = _pitch_resample(x, float(layer.get("pitch", 1.0)))
            x = _fft_filter(x, layer.get("hp_hz"), layer.get("lp_hz"))
            x = x / (float(np.abs(x).max()) + 1e-9)
        gain = 10.0 ** (float(layer.get("gain_db", 0.0)) / 20.0)
        offset = max(0, int(SR * float(layer.get("offset_ms", 0.0)) / 1000.0))
        parts.append((offset, x * gain))

    if not parts:
        raise ValueError("Layer recipe requires at least one layer.")
    total_n = max(o + x.size for o, x in parts)
    mix = np.zeros(total_n, dtype=np.float64)
    for o, x in parts:
        mix[o : o + x.size] += x

    drive = float(recipe.get("drive", 1.0))
    if drive > 1.0:
        mix = np.tanh(mix * drive / (float(np.abs(mix).max()) + 1e-9))

    mix = clean_signal(mix, SR, str(recipe.get("kind", "other")))
    mix = loudness_match(mix)
    write_wav_mono(out_path, mix, SR)
    return {"ok": True, "file": str(out_path.resolve()), "dur_s": round(mix.size / float(SR), 3), **quality_flags(mix, SR)}


def build_audition_page(root: Path, *, notes: dict[str, str] | None = None, title: str = "kinearc Sound Audition") -> Path:
    """Write interactive Keep / Maybe / No + notes HTML audition page with clipboard export."""
    root = Path(root).resolve()
    notes_map = dict(notes or {})
    groups: dict[str, list[Path]] = {}
    for f in sorted(root.rglob("*")):
        if f.is_file() and f.suffix.lower() in {".wav", ".mp3", ".ogg", ".m4a"}:
            grp = f.parent.relative_to(root).as_posix() or "."
            groups.setdefault(grp, []).append(f)

    sections: list[str] = []
    for grp, files in groups.items():
        cards: list[str] = []
        for f in files:
            rel = f.relative_to(root).as_posix()
            hint = notes_map.get(f.name, notes_map.get(rel, ""))
            bad_cls = " bad" if "[" in hint else ""
            cards.append(
                f'<div class="card{bad_cls}" data-id="{html.escape(rel)}">'
                f'<div class="name">{html.escape(f.stem)}</div>'
                f'<div class="hint">{html.escape(hint)}</div>'
                f'<audio controls preload="metadata" src="{html.escape(rel)}"></audio>'
                f'<div class="btns">'
                f'<button data-v="keep">Keep</button>'
                f'<button data-v="maybe">Maybe</button>'
                f'<button data-v="no">No</button>'
                f'<input class="note" placeholder="note..." />'
                f"</div></div>"
            )
        sections.append(f"<h2>{html.escape(grp)}</h2><div class='grid'>{''.join(cards)}</div>")

    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{html.escape(title)}</title>
<style>
body{{font-family:system-ui,sans-serif;background:#0b0e16;color:#e8edf6;margin:24px;}}
header{{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:18px;}}
h1{{font-size:20px;margin:0;}} h2{{font-size:14px;color:#7dd3fc;margin:22px 0 10px;text-transform:uppercase;letter-spacing:.06em;}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));gap:12px;}}
.card{{background:#141926;border:1px solid #263047;border-radius:12px;padding:12px;}}
.card.bad{{border-color:#f43f5e;}}
.name{{font-weight:700;font-size:14px;margin-bottom:4px;word-break:break-all;}}
.hint{{font-size:12px;color:#94a3b8;min-height:16px;margin-bottom:8px;}}
audio{{width:100%;height:34px;margin-bottom:8px;}}
.btns{{display:flex;gap:6px;align-items:center;}}
button{{background:#1e2638;color:#e2e8f0;border:1px solid #334155;border-radius:7px;padding:5px 10px;cursor:pointer;font-size:12px;}}
button.on[data-v="keep"]{{background:#059669;border-color:#10b981;color:#fff;}}
button.on[data-v="maybe"]{{background:#d97706;border-color:#f59e0b;color:#fff;}}
button.on[data-v="no"]{{background:#be123c;border-color:#f43f5e;color:#fff;}}
.note{{flex:1;background:#0c101a;border:1px solid #263047;border-radius:7px;color:#e2e8f0;padding:5px 8px;font-size:12px;}}
#copyBtn{{background:#2563eb;border-color:#3b82f6;color:#fff;font-weight:700;padding:8px 14px;}}
</style></head><body>
<header><h1>{html.escape(title)}</h1><button id="copyBtn">Copy Picks JSON</button></header>
{"".join(sections)}
<script>
const key = "kinearc_audition_" + location.pathname;
const state = JSON.parse(localStorage.getItem(key) || "{{}}");
const save = () => localStorage.setItem(key, JSON.stringify(state));
document.querySelectorAll(".card").forEach((c) => {{
  const id = c.dataset.id;
  const st = state[id] || {{}};
  const inp = c.querySelector(".note");
  inp.value = st.note || "";
  const sync = () => c.querySelectorAll("button[data-v]").forEach((b) => b.classList.toggle("on", b.dataset.v === (state[id]?.v || "")));
  sync();
  c.querySelectorAll("button[data-v]").forEach((b) => b.onclick = () => {{
    state[id] = {{ ...(state[id] || {{}}), v: state[id]?.v === b.dataset.v ? "" : b.dataset.v }};
    save(); sync();
  }});
  inp.oninput = () => {{ state[id] = {{ ...(state[id] || {{}}), note: inp.value }}; save(); }};
}});
document.getElementById("copyBtn").onclick = async () => {{
  await navigator.clipboard.writeText(JSON.stringify(state, null, 2));
  const b = document.getElementById("copyBtn"); b.textContent = "Copied!"; setTimeout(() => b.textContent = "Copy Picks JSON", 1400);
}};
</script></body></html>"""
    out = root / "index.html"
    out.write_text(page, encoding="utf-8")
    return out


def run_sfx_batch(
    jobs_json: Path,
    out_dir: Path,
    *,
    takes: int = 3,
    seed: int = 1234,
    mode: str = "auto",
    steps: int = 36,
) -> dict[str, Any]:
    """Generate multi-take SFX for a job list (1 Stable Audio Open model load in tier2, or fast Tier-1 synth)."""
    jobs = json.loads(jobs_json.read_text(encoding="utf-8-sig"))
    out_dir.mkdir(parents=True, exist_ok=True)
    status = ai_bridge.check_ai_status()
    sa_ready = bool(status["backends"]["stable_audio"]["ready"])
    use_tier2 = mode == "tier2" or (mode == "auto" and sa_ready and any(j.get("prompt") for j in jobs))

    report_items: list[dict[str, Any]] = []
    notes: dict[str, str] = {}

    if use_tier2 and sa_ready:
        ai_py = ai_bridge.find_ai_python()
        assert ai_py is not None
        spec_file = out_dir / ".batch_spec.json"
        spec_file.write_text(
            json.dumps(
                {
                    "jobs": jobs,
                    "out_dir": str(out_dir.resolve()),
                    "takes": int(takes),
                    "seed": int(seed),
                    "steps": int(steps),
                    "negative": ai_bridge.STABLE_AUDIO_NEGATIVE,
                }
            ),
            encoding="utf-8",
        )
        worker = f"""
import json, sys, wave, numpy as np, torch
from pathlib import Path
from diffusers import StableAudioPipeline

spec = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
out = Path(spec["out_dir"])
pipe = StableAudioPipeline.from_pretrained({ai_bridge.STABLE_AUDIO_MODEL!r}, torch_dtype=torch.float16, local_files_only=True).to("cuda")
sr = int(pipe.vae.sampling_rate)
results = []
for j_idx, job in enumerate(spec["jobs"]):
    prompt = job.get("prompt") or job.get("name", "tactile mechanical impact")
    dur = float(job.get("duration") or 2.0)
    gen = torch.Generator("cuda").manual_seed(int(spec["seed"]) + j_idx * 13)
    audios = pipe(
        prompt,
        negative_prompt=job.get("negative_prompt", spec["negative"]),
        num_inference_steps=int(job.get("steps", spec["steps"])),
        audio_end_in_s=dur,
        num_waveforms_per_prompt=int(spec["takes"]),
        generator=gen,
    ).audios
    files = []
    for k in range(audios.shape[0]):
        arr = audios[k].float().cpu().numpy().T
        peak = float(np.abs(arr).max()) or 1.0
        arr = (arr / peak) * 0.89
        f = out / f"{{job['name']}}_take{{k + 1}}.wav"
        with wave.open(str(f), "wb") as wf:
            wf.setnchannels(arr.shape[1]); wf.setsampwidth(2); wf.setframerate(sr)
            wf.writeframes((np.clip(arr, -1.0, 1.0) * 32767.0).astype("<i2").tobytes())
        files.append(str(f))
    results.append({{"name": job["name"], "files": files}})
print("@@BATCH@@" + json.dumps(results))
"""
        try:
            res = ai_bridge.run_isolated_gpu_job(
                [str(ai_py), "-c", worker, str(spec_file)],
                min_free_vram_mb=4800,
                timeout_sec=420.0,
            )
            if res.returncode != 0:
                raise RuntimeError(f"Stable Audio batch failed: {res.stderr[-500:]}")
            lines = [ln for ln in res.stdout.splitlines() if ln.startswith("@@BATCH@@")]
            raw_res = json.loads(lines[-1][len("@@BATCH@@") :])
        finally:
            spec_file.unlink(missing_ok=True)

        for job, r_item in zip(jobs, raw_res):
            kind = str(job.get("kind", "other"))
            take_rows = []
            for fp_s in r_item["files"]:
                fp = Path(fp_s)
                q = clean_wav_file(fp, kind=kind)
                take_rows.append({"file": fp.name, **q})
                flag_txt = f" [{', '.join(q['flags'])}]" if q["flags"] else ""
                notes[fp.name] = f"tier2-ai | {job.get('prompt', '')[:60]}{flag_txt}"
            report_items.append({"name": job["name"], "kind": kind, "tier": "tier2_stable_audio", "takes": take_rows})
    else:
        for j_idx, job in enumerate(jobs):
            kind = str(job.get("kind", "other"))
            preset = str(job.get("synth") or ("whoosh" if kind == "whoosh" else "metallic" if kind == "impact" else "thump"))
            take_rows = []
            for k in range(int(takes)):
                fp = out_dir / f"{job['name']}_take{k + 1}.wav"
                sig = _synth_layer({"synth": preset, "len_ms": float(job.get("duration", 0.5)) * 1000.0, "freq": 68.0 + k * 14.0}, seed + j_idx * 10 + k)
                sig = loudness_match(clean_signal(sig, SR, kind))
                write_wav_mono(fp, sig, SR)
                q = quality_flags(sig, SR)
                take_rows.append({"file": fp.name, **q})
                notes[fp.name] = f"tier1-synth ({preset})"
            report_items.append({"name": job["name"], "kind": kind, "tier": "tier1_synth", "takes": take_rows})

    rep_path = out_dir / "batch_report.json"
    rep_path.write_text(json.dumps({"items": report_items}, indent=2), encoding="utf-8")
    page = build_audition_page(out_dir, notes=notes, title=f"kinearc SFX Batch ({len(report_items)} jobs)")
    return {"ok": True, "out_dir": str(out_dir.resolve()), "items": len(report_items), "tier2_used": bool(use_tier2 and sa_ready), "page": str(page)}


def render_sound_board(board_spec: dict[str, Any], out_dir: Path, base: Path = Path(".")) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    report: dict[str, Any] = {"moments": []}
    notes: dict[str, str] = {}
    for m in board_spec.get("moments") or []:
        mdir = out_dir / m["id"]
        mdir.mkdir(parents=True, exist_ok=True)
        files = []
        kind = str(m.get("kind", "other"))
        for t in m.get("takes") or []:
            src = Path(t["file"])
            if not src.is_absolute():
                src = (base / src).resolve()
            a = _pitch_resample(read_mono(src, SR), float(t.get("pitch", 1.0)))
            a = loudness_match(clean_signal(a, SR, kind))
            dst = mdir / f"{t.get('prefix', 'take')}_{_slug(t.get('label') or src.stem)}.wav"
            write_wav_mono(dst, a, SR)
            notes[dst.name] = f"{t.get('source', '')} | {t.get('licence', '')}".strip(" |")
            files.append({"file": dst.relative_to(out_dir).as_posix(), "from": str(t["file"]), "licence": t.get("licence")})
        for r in m.get("blends") or []:
            dst = mdir / f"blend_{_slug(r['name'])}.wav"
            res = render_layer_recipe({**r, "kind": r.get("kind", kind)}, dst, base)
            notes[dst.name] = "blend: " + " + ".join(str(L.get("synth") or Path(L["file"]).stem[:24]) for L in r.get("layers", []))
            files.append({"file": dst.relative_to(out_dir).as_posix(), "recipe": r, "dur_s": res["dur_s"]})
        report["moments"].append({"id": m["id"], "kind": kind, "files": files})
    (out_dir / "board_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    page = build_audition_page(out_dir, notes=notes, title=str(board_spec.get("title", "kinearc Sound Board")))
    return {"ok": True, "out_dir": str(out_dir.resolve()), "moments": len(report["moments"]), "page": str(page)}


def index_library(root: Path, rebuild: bool = False) -> dict[str, Any]:
    idx_path = root / INDEX_NAME
    if idx_path.is_file() and not rebuild:
        return json.loads(idx_path.read_text(encoding="utf-8"))
    items = []
    for f in sorted(root.rglob("*")):
        if not f.is_file() or f.suffix.lower() not in AUDIO_EXT:
            continue
        dur = 0.0
        try:
            out = subprocess.check_output(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(f)],
                text=True,
                timeout=15,
            ).strip()
            dur = float(out) if out else 0.0
        except Exception:
            pass
        rel = f.relative_to(root)
        items.append({"path": rel.as_posix(), "pack": rel.parts[0] if len(rel.parts) > 1 else "", "name": f.stem, "dur_s": round(dur, 3)})
    data = {"root": str(root.resolve()), "count": len(items), "items": items}
    idx_path.write_text(json.dumps(data, indent=1), encoding="utf-8")
    return data


def _words(s: str) -> list[str]:
    return [w for w in re.split(r"[^a-z0-9]+", s.lower()) if w]


def search_library(root: Path, queries: list[str], *, max_dur: float | None = None, limit: int = 60) -> list[dict[str, Any]]:
    data = index_library(root)
    qs = [_words(q) for q in queries if q.strip()]
    hits = []
    for it in data["items"]:
        hay = set(_words(it["pack"] + " " + it["name"]))
        score = sum(1 for q in qs if q and all(any(h.startswith(w) for h in hay) for w in q))
        if not score:
            continue
        if max_dur is not None and it["dur_s"] > max_dur:
            continue
        hits.append({**it, "score": score})
    hits.sort(key=lambda h: (-h["score"], h["dur_s"]))
    return hits[:limit]


def pick_library(root: Path, out_dir: Path, queries: list[str], *, max_dur: float | None = None, kind: str = "other", limit: int = 40) -> dict[str, Any]:
    hits = search_library(root, queries, max_dur=max_dur, limit=limit)
    out_dir.mkdir(parents=True, exist_ok=True)
    notes: dict[str, str] = {}
    written = []
    for h in hits:
        pack = _safe_name(h["pack"], 42) or "library"
        dst = out_dir / pack / (_safe_name(h["name"], 72) + ".wav")
        dst.parent.mkdir(parents=True, exist_ok=True)
        q = clean_wav_file(root / h["path"], dst=dst, kind=kind)
        notes[dst.name] = f"{h['pack']} ({h['dur_s']}s)"
        written.append({"file": dst.relative_to(out_dir).as_posix(), "source": h["path"], "pack": h["pack"]})
    (out_dir / "library_picks.json").write_text(json.dumps({"root": str(root), "queries": queries, "files": written}, indent=2), encoding="utf-8")
    page = build_audition_page(out_dir, notes=notes, title=f"Library Picks: {', '.join(queries)}")
    return {"ok": True, "out_dir": str(out_dir.resolve()), "files": len(written), "page": str(page)}


def analyze_reference_sfx(src: Path, out_dir: Path, *, top: int = 12) -> dict[str, Any]:
    """Detect sharpest spectral-flux onset events in a reference video/audio clip and export audition snippets."""
    a = read_mono(src, SR)
    if a.size < int(0.2 * SR):
        raise ValueError("Reference clip is too short to analyze.")
    hop, win = 512, 2048
    frames = 1 + max(0, (a.size - win) // hop)
    hann = np.hanning(win)
    mags = np.empty((frames, win // 2 + 1), dtype=np.float64)
    for i in range(frames):
        seg = a[i * hop : i * hop + win]
        mags[i] = np.log1p(np.abs(np.fft.rfft(seg * hann)) * 40.0)
    flux = np.maximum(0.0, np.diff(mags, axis=0)).sum(axis=1)
    scale = float(np.percentile(flux, 99)) + 1e-9
    norm_flux = (flux - float(np.median(flux))) / scale
    min_dist = max(1, int(0.18 * SR / hop))

    peaks: list[int] = []
    for i in range(1, len(norm_flux) - 1):
        if norm_flux[i] > 0.35 and norm_flux[i] >= norm_flux[i - 1] and norm_flux[i] >= norm_flux[i + 1]:
            if not peaks or (i - peaks[-1]) >= min_dist:
                peaks.append(i)
            elif norm_flux[i] > norm_flux[peaks[-1]]:
                peaks[-1] = i

    peaks.sort(key=lambda idx: -norm_flux[idx])
    out_dir.mkdir(parents=True, exist_ok=True)
    ev_dir = out_dir / "events"
    ev_dir.mkdir(parents=True, exist_ok=True)
    events = []
    for rank, p_idx in enumerate(peaks[:top], start=1):
        t_sec = round(p_idx * hop / float(SR), 3)
        i0 = max(0, int((t_sec - 0.02) * SR))
        i1 = min(a.size, int((t_sec + 0.68) * SR))
        snip = clean_signal(a[i0:i1], SR, "other")
        wav_p = ev_dir / f"ev{rank:02d}_{t_sec:.2f}s.wav"
        write_wav_mono(wav_p, snip, SR)
        events.append({"rank": rank, "time_s": t_sec, "strength": round(float(norm_flux[p_idx]), 2), "file": wav_p.name})

    (out_dir / "reference_report.json").write_text(json.dumps({"source": src.name, "events": events}, indent=2), encoding="utf-8")
    page = build_audition_page(out_dir, title=f"Reference SFX Events: {src.name}")
    return {"ok": True, "events_exported": len(events), "out_dir": str(out_dir.resolve()), "page": str(page)}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="sfx_suite.py", description="kinearc full SFX creation suite (Stable Audio Open AI batch, layering, sound boards, local libraries & auditioning).")
    sub = parser.add_subparsers(dest="command", required=True)

    p_b = sub.add_parser("batch", help="Generate multi-take SFX via Stable Audio Open 1.0 (tier2) or Tier-1 synth.")
    p_b.add_argument("jobs_json", help="JSON array of {name, kind, prompt, duration}")
    p_b.add_argument("out_dir", help="Output audition directory")
    p_b.add_argument("--takes", type=int, default=3)
    p_b.add_argument("--seed", type=int, default=1234)
    p_b.add_argument("--mode", choices=("auto", "tier1", "tier2"), default="auto")
    p_b.add_argument("--steps", type=int, default=36)

    p_l = sub.add_parser("layer", help="Render a multi-layer SFX recipe JSON to loudness-matched WAV.")
    p_l.add_argument("recipe_json")
    p_l.add_argument("output_wav")
    p_l.add_argument("--base", default=".")

    p_bd = sub.add_parser("board", help="Render a loudness-matched per-moment sound board with Keep/Maybe/No page.")
    p_bd.add_argument("board_json")
    p_bd.add_argument("out_dir")
    p_bd.add_argument("--base", default=".")

    p_lib = sub.add_parser("library", help="Index, search, or pick sounds from a local CC0 / Sonniss library.")
    p_lib.add_argument("action", choices=("index", "search", "pick"))
    p_lib.add_argument("root")
    p_lib.add_argument("args", nargs="*")
    p_lib.add_argument("--max-dur", type=float, default=None)
    p_lib.add_argument("--kind", default="other")
    p_lib.add_argument("--limit", type=int, default=40)
    p_lib.add_argument("--rebuild", action="store_true")

    p_ref = sub.add_parser("reference", help="Extract onset SFX events & audition snippets from a reference clip.")
    p_ref.add_argument("source")
    p_ref.add_argument("out_dir")
    p_ref.add_argument("--top", type=int, default=12)

    p_cl = sub.add_parser("clean", help="Trim silence, cap length, fade, and peak-normalize a WAV.")
    p_cl.add_argument("input")
    p_cl.add_argument("--out", default=None)
    p_cl.add_argument("--kind", default="other")

    p_au = sub.add_parser("audition", help="Build interactive Keep/Maybe/No HTML audition page for a folder.")
    p_au.add_argument("folder")
    p_au.add_argument("--title", default="kinearc Sound Audition")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "batch":
        res = run_sfx_batch(Path(args.jobs_json), Path(args.out_dir), takes=args.takes, seed=args.seed, mode=args.mode, steps=args.steps)
    elif args.command == "layer":
        recipe = json.loads(Path(args.recipe_json).read_text(encoding="utf-8"))
        res = render_layer_recipe(recipe, Path(args.output_wav), Path(args.base))
    elif args.command == "board":
        spec = json.loads(Path(args.board_json).read_text(encoding="utf-8"))
        res = render_sound_board(spec, Path(args.out_dir), Path(args.base))
    elif args.command == "library":
        root = (ai_bridge.get_ai_paths()["repos"].parent / "libraries") if str(args.root).lower() == "auto" else Path(args.root)
        if args.action == "index":
            res = index_library(root, rebuild=args.rebuild)
        elif args.action == "search":
            res = {"hits": search_library(root, args.args, max_dur=args.max_dur, limit=args.limit)}
        else:
            if len(args.args) < 2:
                raise ValueError("library pick requires <out_dir> <query1> [query2 ...]")
            res = pick_library(root, Path(args.args[0]), args.args[1:], max_dur=args.max_dur, kind=args.kind, limit=args.limit)
    elif args.command == "reference":
        res = analyze_reference_sfx(Path(args.source), Path(args.out_dir), top=args.top)
    elif args.command == "clean":
        res = clean_wav_file(Path(args.input), dst=Path(args.out) if args.out else None, kind=args.kind)
    elif args.command == "audition":
        page = build_audition_page(Path(args.folder), title=args.title)
        res = {"ok": True, "page": str(page)}
    else:
        return 1
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
