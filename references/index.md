# Guides by step

Open only the guide for the current step. For a whole video, `kinearc next` prints the right part by itself.

| Domain / Step | Read |
| :--- | :--- |
| Unified Anti-Slop Rules, 4 Gates, Frame Fill, Asset Ladder & Audio Craft | `references/design-system.md` + `references/anti-ai-slop.md` |
| Director Shot Sheet (Pacing Table, 12-Field Storyboard, Shot Variety & Animation Laws) | `references/director-shot-sheet.md` |
| Motion Craft Taxonomy, 60fps Speed-Graph & Transition Grammar | `references/motion-craft-taxonomy.md` |
| GPU/VRAM Hardware Tiers, Model Selection & 3-Tier Audio Policy | `references/hardware-tiers.md` |
| Where Pictures and Sound Come From | `references/sourcing.md` |
| Assets, Scenes, Preview, Render & `kinearc check` | `references/build-and-check.md` |
| Sound Effects from Recordings, Synth Notes and Grains (`sfx build` / `sfx-hybrid` / `sfx check` / `sfx-balance`) | `references/sound-effects.md` |
| Native WebCodecs/CDP 4K Engine & `kinearc_cli.py` | `references/kinearc-engine.md` |
| Shorts, Optional Local AI, Voice Engines, AI Music & Auto-Dub | `references/shorts-pipeline.md` |
| 1:1 Video-to-Code CV Motion Cloning (`extract` / `track` / `verify`) | `references/video-cloning.md` |
| Original Piece from a Reference: Concept, Beat Mapping, Final Checks (`micro-audit` / `beat-sync`) | `references/reference-to-original.md` |
| Three Concepts as Rough Moving Versions (`kinearc animatic`) | `references/animatic.md` |
| Shot Changes Without Cuts (`assets/craft/kinearc-flow.js`, `kinearc-dots.js`) | `references/flowing-transitions.md` |
| Rubber 3D Objects That Melt Into Each Other (`assets/craft/kinearc-soft3d.js`) | `references/soft-3d.md` |
| One Hero Changing Into Other Things on the Beat (`assets/craft/kinearc-morph.js`) | `references/hero-morphs.md` |
| Original Song from a Reference, Code-Made Music, Effects over Music (`ear` / `song` / `sfx-balance`) | `references/song-from-reference.md` |
| Audio Mixing, Sidechain Ducking & Screen Footage | `references/audio-and-footage.md` |
| Live Trend Research & Viral Reference Deconstruction | `references/trend-research.md` |
| 3D Scenes (WebGL2 / Three.js / Headless Blender), cinematic Three.js shots | `references/3d.md` |
| Optional: finish in ArtCraft, with every asset and layer as its own editable file (`kinearc layers`) | `references/artcraft.md` |
| Color Grading, LUT Looks (`assets/craft/kinearc-grade.js`), Halation/Grain, Reference Color Match | `references/grading.md` |
| Interactive Scroll/Web Timelines & Ad Craft | `references/web-interactive.md`, `references/ad-craft.md` |
| Optional External Engines | `references/remotion.md`, `references/motion-canvas.md`, `references/manim.md`, `references/ffmpeg.md` |

## Commands by job

Most videos need the first row and a few from the others. `kinearc --help` says what each command does.

| Job | Commands |
| :--- | :--- |
| Every video | `doctor`, `next`, `manifest`, `preview`, `stills`, `render`, `layers`, `board`, `check` |
| Plan and score an idea | `trend`, `shots`, `animatic`, `storyboard`, `audit` |
| Voice and captions | `voice`, `captions`, `speech-check` |
| Music | `bgm`, `song`, `song-check`, `ear`, `beat-sync` |
| Sound effects and mixing | `sfx`, `sfx-hybrid`, `sfx-balance`, `sfx-pack`, `extract-audio`, `autocue`, `audio` |
| Footage, finishing and publishing | `face`, `grade`, `ui`, `cover`, `publish` |
| Pictures, 3D and local AI | `media`, `sprite-prep`, `vfx-flipbook`, `catalog`, `asset3d`, `forge3d`, `blender`, `ai`, `comfy` |
| Copy a reference video | `extract`, `track`, `measure`, `verify`, `micro-audit` |

## Shared steps

- Assets, scenes, preview, grade, render and final checks: `references/build-and-check.md`.
- Effects from real recordings, several takes, balance: `references/sound-effects.md`. `kinearc autocue` collects `@cue` directives from scenes.
- After any revision, `kinearc check new.mp4 --previous approved.mp4 --expect <seconds>` shows whether something else changed.
- Interactive workbench: `python scripts/kinearc_ui.py` (live HTML or MP4 comparison, safe zones, loupe, waveform with cue markers, mix, pause trimming, export through `/api/render`).

## Four gates: the owner picks every creative choice

A new video uses all four. A small revision, a test shot or a new version of an approved video uses only the gates listed under "Match the gates to the job" in `references/design-system.md`. What is shown at each gate depends on the workflow:

| Gate | narrated | footage | music-led | clone-study |
| :--- | :--- | :--- | :--- | :--- |
| 1. Brief | script, shot sheet | the cut, list of inserts | concept, storyboard by second | scope |
| 2. Style frames | 2-3 stills | face, caption, insert | 3 finished stills | 3 rebuilt frames beside the original |
| 3. Sound | voice, music, effects | voice, bed, effects | the song, then effects | rebuilt sound, if wanted |
| 4. Final review | board and `kinearc check` | board and `kinearc check` | board and `kinearc check` | `kinearc check` with the reference |

- **Before Gate 2**, lock one palette, font family, camera and light setup and material family in `design-manifest.json`.
- **Gate 2** goes on a board with live "Your Mix" and Copy Picks (`kinearc board build`). Lock the picks with `kinearc manifest lock`.
- **Gate 3** goes on a listening page with Keep/Maybe/No (`kinearc media sfx-audition`, `kinearc sfx board`). Never put silent placeholders or unapproved sounds into the final cut.
- **Gate 4** shows approved frames next to the same moments of the render, the results of `kinearc check`, and what was not checked.

## Cross-Skill Handoffs (Avoid Overlap)

Use these companion skills when a step or format belongs to them instead of rebuilding it inside `kinearc`:

| Need | Skill |
| :--- | :--- |
| Anti-cliche hooks, concepts, titles, visual metaphors (Gate 1) | `antialgorithm` |
| Narrative script beats, dialogue, and scene pacing | `screenplay-and-scene-writing` (then `humanizer` for EN or `anti-ai-writer` for ID prose polish) |
| Film-director shot list, lens grammar, and AI video prompts | `shot-director` |
| Easing curves, choreography, and classic animation principles | `motion-design` |
| Separate green-screen / ProRes 4444 alpha captions for After Effects | `captions` (consumes `words.json`) |
| Interactive offline 3D CAD / conceptual explainer ("how does X work?") | `visualize` |
| Rotatable fake-3D pixel-art props or turntables | `sprite-stacking` |
| Dedicated vertical cartoon 2D-in-3D Remotion story shorts (Formula B/C) | `cartoon-3d-short` |
| Dedicated Minecraft EN+ID formula short scripts or Remotion fiction | `minecraft-shorts`, `minecraft-story` |

## Mandatory Cloning & Broadcast Invariants

1. **Zero Jitter & Plateau Locking (Cloning):** Lock resting coordinates to `HOLD_PLATEAU` windows from `track_objects.py`, anchor child icons to parent container edges, apply full measured `bop_scale_ratio`, and use directional SVG shutter blur driven by instantaneous velocity.
2. **100% Deterministic Time:** Every scene drives all transforms exclusively from `window.kinearc.seek(t)` / `renderAt(t)` (never wall-clock timers).
3. **4K Scaling Without Rewriting Layout:** Author at logical `1080×1920` or `1920×1080` and render sharp 4K via `--scale 2` (`?scale=2`).

Engine: `engine/render.mjs` (`v3.0`, WebCodecs/CDP), up to 4K at 60 fps.
