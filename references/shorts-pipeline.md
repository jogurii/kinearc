# Viral Shorts, Free Voiceover & Hybrid 3D Pipeline (`kinearc` v4)

Use this guide when producing vertical **`9:16` (`1080×1920 @ 60fps`)** TikTok, YouTube Shorts, or Instagram Reels explainers with voice-first timing, kinetic captions, `.glb` 3D assets, headless Blender 4.2 OPTIX renders, and `-14 LUFS` mastered audio.

---

## 1. Shared Local AI Bridge (`kinearc ai`)

Core `kinearc` remains zero-npm with minimal Python dependencies (`opencv-python`, `numpy`). Optional local GPU models (Blender `bpy`, `TripoSR`, `Hunyuan3D-2`, `UniRig`, `MoMask`, `Stable Audio Open 1.0`, `faster-whisper`, `f5-tts`, `chatterbox`) run inside an isolated off-`C:` `.venv_ai` configured via `KINEARC_AI_DIR` (or shared automatically with `ROBLOX_FORGE_AI_DIR` and the same `gpu_slot.lock` file so 8 GB GPUs never collide).

```bash
python scripts/kinearc_cli.py ai status
python scripts/kinearc_cli.py ai image-to-3d --image concept.png --out assets/hero.glb
python scripts/kinearc_cli.py ai sfx-ai --prompt "heavy metallic clamp lock, close mic, dry" --out audio/clamp.wav --duration 1.6
```

---

## 2. Free ElevenLabs-Alternative TTS & Word Alignment (`kinearc voice`)

Supports **Indonesian (`id`)** and **English (`en`)** narration with `*emphasis*` markup and millisecond `words.json`:

| Engine (`--engine`) | Languages | Hardware | Notes |
| :--- | :--- | :--- | :--- |
| `edge` (Tier 0 default) | ID + EN + 100+ | 0 VRAM, instant | Presets: `id-male` (`id-ID-ArdiNeural`), `id-female` (`id-ID-GadisNeural`), `en-male` (`en-US-AndrewMultilingualNeural`), `en-female` (`en-US-AvaMultilingualNeural`). Native `WordBoundary` timestamps. |
| `kokoro` (Tier 1 offline) | EN | CPU / low VRAM | Apache-2.0 `kokoro-onnx` 82M local narrator. |
| `f5` / `chatterbox` (Tier 2 clone) | ID + EN | 6-8 GB GPU | Zero-shot 3-10s voice cloning via `--ref-audio` under `gpu_slot.lock`. |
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

## 8. Additional Production Tools (v4.2)

- **Named Voice Clone Profiles:** Save once, reuse as `"voice": "profile:host_id"` in any storyboard:
  ```bash
  python scripts/kinearc_cli.py voice profile save --name host_id --engine f5 --lang id --ref-audio ref.wav --ref-text "Halo dunia"
  python scripts/kinearc_cli.py voice profile list
  ```
- **Deterministic 60fps Lip-Sync Envelope:** Auto-written to `audio/voice_envelope.json` during `storyboard compile|dub` (or manually via `kinearc voice envelope --audio voice.wav --words words.json --out voice_envelope.json`) to drive `kinearc-character.js` (`ink-stick`, `editorial-mascot`, `talking-object`, `halftone-host`).
- **Broadcast Voice Polish & Word-Level SFX Sync:** Enabled by default in compiled storyboards (`voice_polish: true`, `auto_word_sfx: true`), applying broadcast vocal EQ/compression + automatic sidechain BGM ducking (`audio_mix.py --voice-polish`).
- **Fast Real-Time Blender Preview (`--eevee`):** Pass `--eevee` to `kinearc blender` for Blender 4.2 EEVEE Next raytraced rendering (~5-10x faster than Cycles). Use `scripts/blender_camera_fx.py` for handheld breathing & damped impact recoil.
- **Auto 3D Prop Generator (`kinearc asset3d`):**
  ```bash
  python scripts/kinearc_cli.py asset3d procedural --kind mannequin --out prop.glb --scene-out prop_orbit.html
  python scripts/kinearc_cli.py asset3d from-image --image ref.png --out prop.glb --backend triposr --scene-out prop_orbit.html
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

See `examples/shorts-showcase-abc/` for a complete side-by-side Indonesian + English demonstration of all three archetypes, `examples/antimatter-truck-v3/` for the flagship Mode 1 (`coded-2d-explainer`) human-paced editorial short, and `references/creator-editing-styles.md` + `references/master-motion-design-craft.md` + `references/character-explainer-styles.md` for creator modes, voice-first SFX ducking, and art direction.
