# Viral Shorts, Free Voiceover & Hybrid 3D Pipeline (`kinearc` v5.0)

Use this guide when producing vertical **`9:16` (`1080×1920 @ 60fps`)** TikTok, YouTube Shorts, or Instagram Reels explainers with voice-first timing, kinetic captions, `.glb` 3D assets, headless Blender 4.2 OPTIX/EEVEE renders, and `-14 LUFS` mastered audio.

---

## 1. Optional Local AI Bridge (`kinearc ai`)

Core `kinearc` remains zero-npm with minimal Python dependencies (`opencv-python`, `numpy`, `edge-tts`). Nothing below needs a local AI model: Edge TTS, procedural 3D and the bundled audio tools cover a full video. Optional local tools (Blender `bpy`, `TripoSR`, `faster-whisper`, `kokoro-onnx`, `chatterbox`) run inside an isolated `.venv_ai` (and optional `.venv_tts`) configured via `KINEARC_AI_DIR` (env var or `~/.kinearc/.env`, defaulting to `~/.kinearc/ai`) and share `gpu_slot.lock` so 6–8 GB VRAM GPUs never collide. AI music and sound effects come from the optional [local-ai-forge](https://github.com/jogurii/local-ai-forge) skill, installed next to `kinearc`.

```bash
python scripts/kinearc_cli.py ai status
python scripts/kinearc_cli.py ai image-to-3d --image concept.png --out assets/hero.glb   # needs the optional TripoSR install
python scripts/kinearc_cli.py ai sfx-ai --prompt "heavy metallic clamp lock, close mic, dry" --out audio/clamp.wav --duration 1.6
```

---

## 2. Free ElevenLabs-Alternative TTS & Word Alignment (`kinearc voice`)

Supports **Indonesian (`id`)** and **English (`en`)** narration with `*emphasis*` markup and millisecond `words.json`:

| Engine (`--engine`) | Languages | Hardware | Notes |
| :--- | :--- | :--- | :--- |
| `edge` (Tier 0 default) | ID + EN + 100+ | 0 VRAM, instant | Presets: `id-male` (`id-ID-ArdiNeural`), `id-female` (`id-ID-GadisNeural`), `en-male` (`en-US-AndrewMultilingualNeural`), `en-female` (`en-US-AvaMultilingualNeural`). Native `WordBoundary` timestamps. |
| `kokoro` (Tier 1 offline) | EN | CPU / low VRAM | Apache-2.0 `kokoro-onnx` 82M local narrator. |
| `voxcpm` (optional voice clone) | ID + EN + 28 langs | 8 GB GPU, or Colab with `--where colab` | VoxCPM2 through the `local-ai-forge` skill, Apache-2.0. Pass `--ref-audio` with `--ref-text` for the closest copy, or `--style` to steer the mood; the model follows only one of the two. |
| `chatterbox` (older voice clone) | EN + 22 langs | 6-8 GB GPU | Chatterbox Multilingual, MIT licence (`cfg_weight=0.46`, `exaggeration=0.42`). Only for cloning a voice from a 5-8 s clip. It has no Indonesian, so `id` is read as Malay (`ms`) with an accent; prefer `voxcpm`, `gemini` or `edge` for Indonesian. |
| `gemini` (cloud) | ID + EN, mixed terms | 0 VRAM, free tier 10 requests per day | Voices such as `Puck` or `Kore`. `--style` is sent apart from the text; a style written into the text gets read aloud. |
| `align` (`faster-whisper`) | ID + EN | CUDA or CPU int8 | Forced word timestamps for any local TTS or human microphone recording. |

```bash
python scripts/kinearc_cli.py voice presets
python scripts/kinearc_cli.py voice speak --text "Pernah kepikiran *kabel* lift *putus*?" --voice id-male --out audio/voice.wav
python scripts/kinearc_cli.py voice align --audio recording.wav --out audio/words.json --lang id
```

---

## 3. Voice-First Storyboard Compiler (`kinearc storyboard`)

Compile a `storyboard.json` (beats, `*emphasis*` words, beat SFX, and `keyword_sfx` anchors) into `timeline.json`, `captions.json`, `audio/cues.json`, and `kinearc.project.json`:

```bash
python scripts/kinearc_cli.py storyboard compile --spec storyboard.json --out-dir my-short
```

---

## 4. Three Short-Form Visual Archetypes (A / B / C)

1. **Archetype A — 2D/3D WebGL Kinetic Explainer:** Fast `engine/render.mjs` HTML/WebGL2 + `assets/craft/kinearc-glb3d.js` + `assets/craft/kinearc-captions.js`.
2. **Archetype B — Full Headless Blender 3D:** Photorealistic Cycles OPTIX cutaway / physics via `python scripts/kinearc_cli.py blender --script scene.py --timeline timeline.json --out plate.mp4` + `audio_mix.py mix --loudnorm`.
3. **Archetype C — Hybrid Blender 3D + `kinearc` Kinetic HUD:** Declare `"plate": "out/blender_plate.mp4"` on a transparent overlay scene in `kinearc.project.json`; `engine/render.mjs` captures transparent CDP PNGs (`?transparent=1`) and pipes them frame-exact over the 3D plate via FFmpeg `overlay` + `-14 LUFS` `loudnorm`.

---

## 5. Speed, BGM, 1-Click Auto-Dubbing & Cover Thumbnails

```bash
# Fast 540x960 @ 15fps 4-sample OPTIX preview (~10x faster than full render)
python scripts/kinearc_cli.py blender --script scene.py --timeline timeline.json --out out/draft.mp4 --draft --device gpu

# Copyright-free procedural mood BGM (tension, mystery, science, cinema, upbeat) or local AI loop
python scripts/kinearc_cli.py bgm synth --mood tension --bars 8 --out audio/bgm_tension.wav

# 1-click Auto-Dub onto an existing 3D plate (zero Blender re-render!)
python scripts/kinearc_cli.py storyboard dub --spec storyboard_en.json --plate out/blender_plate.mp4 --out-dir dub_en --voice en-male --render-out out/short_en.mp4

# Auto-Cover grid-safe thumbnail from climax frame
python scripts/kinearc_cli.py cover --video out/short_en.mp4 --timeline dub_en/timeline.json --title "WHY LIFTS NEVER FALL" --badge "ENGINEERING" --out out/cover_en.png
```

## 5b. Hook, Publishing & Learning From Results

- **Stay on the problem after the hook.** Dates and background can wait. Change the picture every 2 to 3 seconds for the first 20 seconds. Example: one short fell from 106% to 51% of viewers between seconds 5 and 17, where the script went back to the origin story over a single still for 12 seconds. That is one video, so treat it as a warning, not a rule.
- **End with a question** the viewer can answer in a comment. A wave goodbye gives them nothing to do.
- **Recheck fast-moving facts** at the primary source right before the final render, and save the page you quoted.
- **Prepare the upload as one package:** title, description with credits, captions per platform, cover, schedule and the comment to pin. YouTube only accepts the pinned comment once the video is public.
- **Pick the time from live data**, such as recent uploads in the niche and the channel's own numbers. Ignore slots with few samples and take the nearest good one.
- **Read results at the same age.** Compare videos at about 24 hours and again at 7 days, per platform. YouTube watch time and shares lag 2 to 3 days. With a handful of views there is nothing to conclude about the video yet.

## 6. Personal Voice Profiles & Additional Production Tools (v5.0)

- **Optional Personal Voice Cloning (Stored Outside Git in `~/.kinearc/voices/`):**
  Any user can optionally register their own voice locally (`KINEARC_VOICES_DIR` override) without ever committing personal recordings to a repo. `profile save --engine auto` picks `voxcpm` for a reference clip when `local-ai-forge` is installed, `chatterbox` when it is not, and `edge` without a clip. Add `--ref-text` with the exact words of the clip. Clone only your own voice or one you have permission to use. Attach emotion/intonation takes with `add-mood`:
  ```bash
  python scripts/kinearc_cli.py voice profile save --name host_en --lang en --ref-audio calm_7s.wav
  python scripts/kinearc_cli.py voice profile add-mood --name host_en --mood excited --ref-audio excited_7s.wav
  python scripts/kinearc_cli.py voice profile list
  ```
  - **Voice Reference Rule:** Cut reference clips to **5–8 seconds (one complete natural sentence)** and keep them **un-denoised** (only optional gentle `highpass=75Hz`; **never** run `afftdn` on reference clips, as spectral denoise blurs vocal formants and degrades clone similarity). Remove AI vocoder hiss on the **output** instead via `audio_mix.py --voice-polish`.
  - Reuse in any storyboard as `"voice": "profile:host_en"` or per-beat `"voice_mood": "excited"`.
- **Deterministic 60fps Lip-Sync Envelope:** Auto-written to `audio/voice_envelope.json` during `storyboard compile|dub` (or manually via `kinearc voice envelope --audio voice.wav --words words.json --out voice_envelope.json`) to drive `kinearc-stage-dom.js` (`mountPuppetLayer`) or `kinearc-character.js`.
- **Broadcast Voice Polish & Word-Level SFX Sync:** Enabled by default in compiled storyboards (`voice_polish: true`, `sfx_duck: true`, `auto_word_sfx: true`), applying AI-vocoder post-clean (`lowpass=11.2kHz` + gentle `afftdn` + soft noise gate + broadcast EQ/comp) and automatic sidechain BGM/SFX ducking (`audio_mix.py --voice-polish --sfx-duck`).
- **Fast Real-Time Blender Preview (`--eevee`):** Pass `--eevee` to `kinearc blender` for Blender 4.2 EEVEE Next raytraced rendering (~5-10x faster than Cycles). Use `scripts/blender_camera_fx.py` for handheld breathing & damped impact recoil.
- **Auto 3D Prop Generator (`kinearc asset3d`):**
  ```bash
  python scripts/kinearc_cli.py asset3d procedural --kind mannequin --out prop.glb --scene-out prop_orbit.html
  python scripts/kinearc_cli.py asset3d from-image --image ref.png --out prop.glb --scene-out prop_orbit.html   # optional TripoSR
  ```
- **Pre-Render Retention Critic (`kinearc audit`):**
  ```bash
  python scripts/kinearc_cli.py audit --timeline timeline.json
  ```
- **Multi-Platform Publish Pack (`kinearc publish`):** Generates `publish_pack.json` + `publish_pack.md` (TikTok, Instagram Reels, YouTube Shorts titles, SEO captions, hashtags & pinned comment bait):
  ```bash
  python scripts/kinearc_cli.py publish --timeline timeline.json
  ```
- **Workbench Social HUD:** In `kinearc ui`, switch Safe Zone dropdown to **`HUD: TikTok`**, **`HUD: Reels`**, or **`HUD: Shorts`** to preview exact platform buttons + 3:4 profile grid crop before rendering.

See `examples/shorts-showcase-abc/` for reference short-form scenes, `references/design-system.md` for the unified anti-slop workflow & 4 creative gates, and `references/styles/` to pick the single matching visual style profile (`editorial-ui-data`, `illustrated-explainer`, `clipper-talking-head`, `hybrid-face-coded`, `3d-breakdown-and-map`).
