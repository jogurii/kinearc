#!/usr/bin/env python3
"""Prepare audited, subtle, scene-matched SFX stems and extended ACE-Step BGM for Antimatter Truck v3."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent.parent
# Sonniss GDC 2026 bundle (free, https://gdc.sonniss.com): its licence forbids redistributing the sounds, so the
# stems are rebuilt locally from your own copy and are not committed. Point KINEARC_SFX_LIBRARY at the unzipped bundle.
_lib = os.environ.get("KINEARC_SFX_LIBRARY")
if not _lib:
    sys.exit("Set KINEARC_SFX_LIBRARY to your unzipped Sonniss GDC 2026 folder (see the comment above).")
SONNISS = Path(_lib)
BUNDLED_SFX = REPO / "assets" / "sfx"
V2_BGM = REPO / "examples" / "antimatter-truck-v2" / "audio" / "bgm_acestep.wav"

AUDIO_DIR = ROOT / "audio"
SFX_DIR = AUDIO_DIR / "sfx"
SFX_DIR.mkdir(parents=True, exist_ok=True)


def run_ffmpeg(args: list[str]) -> None:
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *args]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg failed: {res.stderr.strip()}")


def prep_stem(src: Path, dst: Path, *, ss: float = 0.0, dur: float = 2.0, af: str = "") -> None:
    if not src.is_file():
        raise FileNotFoundError(f"Missing audio source: {src}")
    fade_out_start = max(0.05, dur - min(0.35, dur * 0.25))
    fade_out_d = min(0.35, dur * 0.25)
    chain = [f"afade=t=in:st=0:d={min(0.12, dur * 0.15):.3f}", f"afade=t=out:st={fade_out_start:.3f}:d={fade_out_d:.3f}"]
    if af:
        chain.insert(0, af)
    run_ffmpeg([
        "-ss", f"{ss:.3f}",
        "-t", f"{dur:.3f}",
        "-i", str(src),
        "-ac", "2", "-ar", "48000",
        "-af", ",".join(chain),
        str(dst),
    ])


def build_bgm() -> None:
    """Seamlessly extend the 38.08s ACE-Step-1.5 track to ~54s using a musical 2.5s crossfade."""
    out_bgm = AUDIO_DIR / "bgm_acestep_v3.wav"
    if not V2_BGM.is_file():
        if out_bgm.is_file():
            print(f"[BGM] Already present -> {out_bgm}")
            return
        raise FileNotFoundError(f"Missing ACE-Step BGM: {V2_BGM}")
    # Take 0..36s and crossfade cleanly into 14..36s so total is ~55.5s with zero clicks
    run_ffmpeg([
        "-i", str(V2_BGM),
        "-i", str(V2_BGM),
        "-filter_complex",
        "[0:a]atrim=start=0:end=35.5,asetpts=PTS-STARTPTS[a0];"
        "[1:a]atrim=start=13.5:end=36.0,asetpts=PTS-STARTPTS[a1];"
        "[a0][a1]acrossfade=d=2.5:c1=tri:c2=tri,aresample=48000[out]",
        "-map", "[out]",
        "-ac", "2", "-ar", "48000",
        str(out_bgm),
    ])
    print(f"[BGM] Ready -> {out_bgm}")


def build_sfx() -> None:
    # 1. Scene 1: Real freight truck pass-by (gentle warm road air, soft lowpass so voice dominates)
    prep_stem(
        SONNISS / "SoundBits - Pass-By - Trains, Trucks & Cars 2" / "VEHFrght_Freight Truck Pass By 22_SNDBTS_PB-TTC2.wav",
        SFX_DIR / "truck_pass.wav",
        ss=0.8, dur=3.4,
        af="highpass=f=90,lowpass=f=1800,loudnorm=I=-22:TP=-2:LRA=7",
    )

    # 2. Scene 2: Real electromagnetic coil pickup hum (subtle precision magnet field)
    prep_stem(
        SONNISS / "344 Audio - East Coast America Vol. 1" / "AMBSubn_Electricity Hum, Lightbulb,  Coil Pickup 01_344 Audio_East Coast America.wav",
        SFX_DIR / "magnet_coil_hum.wav",
        ss=0.4, dur=2.6,
        af="highpass=f=110,lowpass=f=2400,loudnorm=I=-23:TP=-2:LRA=7",
    )

    # 2b. Scene 2 keyword ("92 antiproton"): Clean subtle crystal glint
    shutil.copy2(BUNDLED_SFX / "crystal_glint.wav", SFX_DIR / "antiproton_glint.wav")

    # 3. Scene 3: Real 100 kHz cryogenic ice fissure crackle (clean high-definition frost)
    prep_stem(
        SONNISS / "Alexander Kopeikin - 100 kHz Designed Ice" / "ice, surface cracking, fissure, fast, hard-003.wav",
        SFX_DIR / "cryo_ice_fissure.wav",
        ss=0.1, dur=1.45,
        af="highpass=f=240,lowpass=f=6800,loudnorm=I=-22:TP=-2:LRA=7",
    )

    # 3b. Scene 3 keyword ("luar angkasa"): Muted deep space roomtone breath
    prep_stem(
        SONNISS / "Cinematic Sound Design - Sci-Fi Drones" / "Roomtone Space Ship Interior Muted.wav",
        SFX_DIR / "deep_space_breath.wav",
        ss=0.5, dur=2.4,
        af="highpass=f=75,lowpass=f=1400,loudnorm=I=-24:TP=-2:LRA=7",
    )

    # 4. Scene 4: Dry analog UI click when physics window appears + realistic low damped road bump thud (ZERO cartoon creak!)
    prep_stem(
        SONNISS / "Epic Stock Media - Board Game - Sound Set Kit for Tabletop and Digital Games" / "UIClick_UI Button Analog Vintage Double Click Neutral Dry Press 11_ESM_BG.wav",
        SFX_DIR / "ui_window_open.wav",
        ss=0.0, dur=0.45,
        af="loudnorm=I=-22:TP=-2:LRA=7",
    )
    prep_stem(
        SONNISS / "The Noisery - Moaning Metal" / "DSGNImpt_Metal Hit Thud Thump Low Ring Geofon 1_The Noisery_Moaning Metal.wav",
        SFX_DIR / "suspension_thud_2g.wav",
        ss=0.0, dur=0.72,
        af="highpass=f=55,lowpass=f=520,loudnorm=I=-21:TP=-2:LRA=7",
    )

    # 5. Scene 5: Real A4 paper turn (map sheet unfurl) + crisp mechanical stamp latch ("0 PARTIKEL HILANG")
    prep_stem(
        SONNISS / "Cinematic Sound Design - Paper Foley" / "A4 Printing Paper Rattle Page Turn Tail.wav",
        SFX_DIR / "map_paper_turn.wav",
        ss=0.15, dur=0.75,
        af="highpass=f=220,lowpass=f=5200,loudnorm=I=-23:TP=-2:LRA=7",
    )
    prep_stem(
        SONNISS / "Epic Stock Media - HD Lock And Mechanism Sound Design Kit" / "MECHLtch_Click Deep Mechanism Latch Button Nearfield Thunk 02_ESM_HDLM.wav",
        SFX_DIR / "stamp_verified.wav",
        ss=0.0, dur=0.48,
        af="lowpass=f=3200,loudnorm=I=-21:TP=-2:LRA=7",
    )

    # 6. Scene 6: Gentle warm bloom chime for universe galaxy reveal
    shutil.copy2(BUNDLED_SFX / "bloom_chime.wav", SFX_DIR / "galaxy_bloom.wav")
    print(f"[SFX] Built {len(list(SFX_DIR.glob('*.wav')))} audited scene-matched stems in {SFX_DIR}")


if __name__ == "__main__":
    build_bgm()
    build_sfx()
