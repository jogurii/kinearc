# Hardware Tiers, Model Selection & Adaptive Audio Policy

`kinearc` adapts to the creator's actual machine instead of assuming one fixed GPU budget. Run `python scripts/kinearc_cli.py doctor` before the first gate to detect GPU VRAM and select the right local/cloud stack before generating assets.

---

## 1. GPU / VRAM Capability Matrix

Every model named here is optional and installed separately. Tier 0 alone is enough to finish a video.

| Tier | Machine Profile | 2D / Visuals & VFX | 3D Assets | Voice / TTS | BGM & SFX |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Tier 0** | CPU-only / iGPU / `<= 4 GB` VRAM | HTML/CSS+SVG motion, curated SVG/PNG cutouts, 2D pixel art, `sprite-stacking`, or cloud image APIs | Lightweight CC0 / procedural `.glb`, `sprite-stacking` | Edge TTS, Kokoro-82M (CPU), or cloud neural TTS | CC0 / Sonniss foley libraries + **Physical-Model Synth (`kinearc sfx-pack`)** |
| **Tier 1** | Mid-Range GPU (`6-8 GB` VRAM, e.g. RTX 3060 / 4060 8GB) | `Z-Image-Turbo` images and `Wan 2.2 5B` clips up to 5 s through `local-ai-forge` (8 GB), full-res Three.js HD-2D | CC0 / procedural `.glb`, `sprite-stacking`, or `Pixal3D` through `local-ai-forge` (8 GB) | Cloud neural TTS (crisp bilingual pronunciation), or optional `Kokoro-82M` / `VoxCPM2` (8 GB) | Sonniss GDC real foley + AI music and foley through `local-ai-forge` (PC or Colab) + physical-model synth for UI/retro |
| **Tier 2** | High-End GPU (`12-16 GB` VRAM, e.g. RTX 4070 Ti / 4080 / 5070 Ti) | `Z-Image-Turbo` and `Wan 2.2 5B` through `local-ai-forge`, IP-Adapter / ControlNet in ComfyUI (character lock), Three.js HD-2D | `Pixal3D` through `local-ai-forge`, or `Hunyuan3D-2mv` multi-view + texture painting (`mesh-paint`) | Cloud neural TTS, or optional `Chatterbox` voice cloning | Sonniss GDC + AI music and foley through `local-ai-forge` (PC or Colab) + physical-model synth |
| **Tier 3** | Workstation GPU (`24 GB+` VRAM, e.g. RTX 3090 / 4090 / 5090) | `Qwen-Image-2512` and `Wan 2.2 14B` (`local-ai-forge` runs both on Colab; on this card use ComfyUI), Blender Cycles OPTIX | `Pixal3D` through `local-ai-forge` + auto-rig (`rig-chains`) | Cloud neural TTS, or optional `Chatterbox` voice cloning | Sonniss GDC + AI music and foley through `local-ai-forge` (PC or Colab) |

### Bilingual & Tech-Term Narration Tip (Local TTS vs Free Cloud Neural TTS)
- Local TTS models (`VoxCPM2`, `Kokoro-82M`) work well offline for single-language scripts, but often mispronounce mixed-language tech loanwords (e.g., English API/code terms inside Indonesian narration).
- When a script mixes languages or needs natural conversational inflection, **free-tier cloud neural TTS** (such as **Gemini 3.8 Flash TTS** `gemini-3.8-flash-tts` via a free API key, with optional style/expression guidance per beat) is often faster and cleaner across all hardware tiers (Tier 0 through Tier 3).

### Sequential VRAM Discipline (Critical for Tier 1 `6-8 GB` GPUs)
- Never keep ComfyUI, local TTS, local BGM, and Chromium WebGL loaded simultaneously on an 8 GB GPU.
- Always run heavy local AI stages sequentially with VRAM unload between stages (`kinearc comfy run` unloads automatically), then close local AI servers before running 60fps Three.js / WebCodecs renders.

---

## 2. Adaptive Audio Sourcing Policy (No Blanket Synth Ban)

For a song made for a music-led piece, the order is in `references/song-from-reference.md`, section 3b: local AI one-shots with Surge XT first, then Colab, then licensed or recorded one-shots, then pure code. The list below is about what each source is good for.

Raw, unshaped sine-wave beeps and harsh white-noise bursts are banned because they sound cheap. Match the audio tier to the machine and visual style (see `references/sourcing.md` Audio Ladder, `references/song-from-reference.md` section 3b, and `references/sound-effects.md`):

1. **Tier 1 (CPU-Friendly DAW Grade & Real Objects):** Free VST3 instruments (`Surge XT` hosted via `pedalboard`, works on Tier 0 CPU and up) for beat-locked BGM and chord-aware UI/graphic SFX, plus real recorded foley (`sonniss-gdc-2026` via `kinearc sfx library` or personal recordings) for physical objects and ambience.
2. **Tier 2 (Local or Colab AI Audio):** Optional [local-ai-forge](https://github.com/jogurii/local-ai-forge) (`kinearc bgm ai` for 2-3 instrument BGM, `kinearc sfx batch` for dry one-shots and foley). Runs on local GPU (8 GB VRAM+) or Google Colab (`--where colab` / `--mode colab`). Ask the owner which one to use, and ask again before switching after a failure.
3. **Tier 3 (Zero-Setup Fallback & Retro UI):** Physical-model procedural synth (`kinearc sfx-pack --style tactile-wood | crisp-glass | cinematic-sub | airy-clean`) and pure-code `kinearc song` for zero-dependency CPU machines, minimal UI clicks, and retro cues.
