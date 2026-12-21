# Hardware Tiers, Model Selection & Adaptive Audio Policy

`kinearc` adapts to the creator's actual machine instead of assuming one fixed GPU budget. Run `python scripts/kinearc_cli.py doctor` at Phase 0 to detect GPU VRAM and select the right local/cloud stack before generating assets.

---

## 1. GPU / VRAM Capability Matrix

| Tier | Machine Profile | 2D / Visuals & VFX | 3D Assets | Voice / TTS | BGM & SFX |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Tier 0** | CPU-only / iGPU / `<= 4 GB` VRAM | HTML/CSS+SVG motion, curated SVG/PNG cutouts, 2D pixel art, `sprite-stacking`, or cloud image APIs | Lightweight CC0 / procedural `.glb`, `sprite-stacking` | Edge TTS, Kokoro-82M (CPU), or cloud neural TTS | CC0 / Sonniss foley libraries + **Physical-Model Synth (`kinearc sfx-pack`)** |
| **Tier 1** | Mid-Range GPU (`6-8 GB` VRAM, e.g. RTX 3060 / 4060 8GB) | ComfyUI with sequential VRAM unload (`SDXL-Lightning`, `Flux.1-Schnell/Dev` Q4/FP8), full-res Three.js HD-2D, short `LTX-Video 2B` clips | `TripoSR` / `Hunyuan3D-2mini` + `mesh-clean`, procedural/brick `.glb`, `sprite-stacking` | `F5-TTS`, `Kokoro-82M`, or cloud neural TTS (for crisp bilingual pronunciation) | Sonniss GDC real foley + `ACE-Step-1.5` (BGM) + `Stable Audio Open 1.0` (dry foley) + physical-model synth for UI/retro |
| **Tier 2** | High-End GPU (`12-16 GB` VRAM, e.g. RTX 4070 Ti / 4080 / 5070 Ti) | `Flux.1-Dev` FP8 + IP-Adapter / ControlNet (character lock), `Wan 2.1` / `LTX-Video` VFX loops, Three.js HD-2D | `Hunyuan3D-2mv` multi-view + PBR texture painting (`mesh-paint`) | `F5-TTS` / `Chatterbox` full precision, or cloud neural TTS | Sonniss GDC + `ACE-Step-1.5` multi-take + `Stable Audio Open 1.0` layered foley + physical-model synth |
| **Tier 3** | Workstation GPU (`24 GB+` VRAM, e.g. RTX 3090 / 4090 / 5090) | `Flux.1-Dev` / `Qwen-Image` BF16, `Wan 2.1 14B` / `HunyuanVideo` cinematic B-roll & VFX, Blender Cycles OPTIX | `Hunyuan3D-2` high-poly + baked PBR + auto-rig (`rig-chains`) | Multi-speaker local cloning with expressive tags | Sonniss GDC + `ACE-Step-1.5` / `YuE` full stems + `Stable Audio Open 1.0` |

### Bilingual & Tech-Term Narration Tip (Local TTS vs Free Cloud Neural TTS)
- Local TTS models (`F5-TTS`, `Chatterbox`, `Kokoro-82M`) work well offline for single-language scripts, but often mispronounce mixed-language tech loanwords (e.g., English API/code terms inside Indonesian narration).
- When a script mixes languages or needs natural conversational inflection, **free-tier cloud neural TTS** (such as **Gemini 3.8 Flash TTS** `gemini-3.8-flash-tts` via a free API key, with optional style/expression guidance per beat) is often faster and cleaner across all hardware tiers (Tier 0 through Tier 3).

### Sequential VRAM Discipline (Critical for Tier 1 `6-8 GB` GPUs)
- Never keep ComfyUI, local TTS, local BGM, and Chromium WebGL loaded simultaneously on an 8 GB GPU.
- Always run heavy local AI stages sequentially with VRAM unload between stages (`kinearc comfy run` unloads automatically), then close local AI servers before running 60fps Three.js / WebCodecs renders.

---

## 2. Adaptive 3-Tier Audio Sourcing Policy (No Blanket Synth Ban)

Raw, unshaped sine-wave beeps and harsh white-noise bursts are banned because they sound cheap. However, `kinearc`'s **physical-modeled synth engine** (`scripts/build_sfx_pack.py`: modal walnut/ceramic/glass resonators, overlap-add Doppler air sweeps, Karplus-Strong plucked strings/bars) is an official **Tier 3** source rather than banned slop:

1. **Tier 1 (Preferred for Real Objects): Real Recorded Foley** (`sonniss-gdc-2026` via `kinearc sfx library` or personal recordings). Best for footsteps, doors, paper, cloth, mechanical switches, and ambient rooms.
2. **Tier 2 (Preferred for Bespoke Music & Custom Foley on Tier 1+ GPUs): Local AI Audio** (`ACE-Step-1.5` for 2-3 instrument BGM, `Stable Audio Open 1.0` for dry tactile foley). Avoid forcing local AI on human vocal reactions (laughs/sighs) or shrill chimes.
3. **Tier 3 (Always Available — CPU-Only Fallback, UI Micro-Clicks & Stylized Retro): Physical-Model Procedural Synth** (`kinearc sfx-pack --style tactile-wood | crisp-glass | cinematic-sub | airy-clean`). Ideal for zero-GPU machines, minimalist UI clicks/taps, subtle hover ticks, and intentional chiptune/retro cues.
