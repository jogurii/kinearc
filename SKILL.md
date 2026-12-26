---
name: kinearc
description: Use when a video should be made, edited, checked or cloned with code. Covers narrated explainers and shorts, talking-head and hybrid edits, music-led motion graphics (logo films, showreels, teasers, channel intros), and 1:1 study clones of a reference video or its sound. Also for single steps such as word-timed captions, voice-over, original music, sound effects from real recordings, audio mixing, color grading, beat-sync checks, before/after comparison of two renders, covers and 4K 60fps rendering from HTML, SVG, Canvas or Three.js scenes.
---

# `kinearc` (v5.5): Video Production, Editing & Motion Cloning from Code

Deterministic video from HTML, SVG, Canvas, Three.js, Blender and real footage, with no external npm dependencies. The `v3.0` engine (`engine/render.mjs`, WebCodecs/CDP) renders up to 4K 60fps. All commands run through `python scripts/kinearc_cli.py <command>`, shortened to `kinearc <command>` in the guides.

## Start here

1. **Choose the workflow by what sets the timing.** Open that one guide and follow it from top to bottom.

| What sets the timing | Workflow | Guide |
| :--- | :--- | :--- |
| A voice-over or script | `narrated` | `references/workflows/narrated.md` |
| A recording of a person | `footage` | `references/workflows/footage.md` |
| A song, no narration | `music-led` | `references/workflows/music-led.md` |
| A reference video to rebuild | `clone-study` | `references/workflows/clone-study.md` |

   If two fit, the voice wins over the music. If the request is one step only (captions, a mix, effects, a grade), skip the workflow and open the guide for that step in the table below.

2. **Choose one look** that the workflow allows. The workflow is how the video is made; the look is how it appears.

| Look | For | Workflows |
| :--- | :--- | :--- |
| `references/styles/editorial-ui-data.md` | Interfaces, charts, data stories | narrated, music-led |
| `references/styles/illustrated-explainer.md` | PNG/SVG illustration, lip-synced cutout puppet | narrated, music-led |
| `references/styles/3d-breakdown-and-map.md` | Real `.glb` teardowns, route maps | narrated, music-led |
| `references/styles/brick-diorama-3d.md` | Brick and toy-diorama sets | narrated, music-led |
| `references/styles/pixel-retro-animated.md` | Animated pixel art, `sprite-stacking` props | narrated, music-led |
| `references/styles/clipper-talking-head.md` | Speaker with clean captions (`kinearc face`) | footage |
| `references/styles/hybrid-face-coded.md` | Speaker with coded inserts (`kinearc face --mode hybrid`) | footage |

3. **Check the machine once:** `kinearc doctor --strict` (`references/hardware-tiers.md` explains the tiers).
4. **Store the choice:** `kinearc manifest init <dir> --workflow <name> --style <look> --title "..."`. `kinearc check` reads it later to run the right checks. `kinearc manifest workflows` prints the workflows with their guides, looks and checks.

When concept, hook, title or palette is open, run the `antialgorithm` skill first. To borrow the look of a website, poster or app, measure it with `extract-taste` before writing `STYLE.md`.

---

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

### Asset Sourcing Ladder (Zero Primitive Code Slop)
Stop at the first rung that produces an authentic, cohesive asset:
1. **Real / Curated:** User talking-head video, real voice recordings, authentic SVG logos/icons, CC0 illustrations, Sonniss GDC foley (`kinearc sfx library ... auto`).
2. **Generated Media + Clean Prep:** Cohesive 2D illustrations via local ComfyUI (`kinearc comfy run <workflow> --out <dir> --prompt "..."`, auto-unloads VRAM) cleaned with `kinearc media cutout in.png out.png --outline 0 --no-shadow` (CIE Lab flood-fill + edge despill) and animated via `mountPuppetLayer()`, OR real `.glb` 3D props via `kinearc forge3d` (multi-view `sheet-split` + `views-to-3d`, `mesh-clean`, `mesh-paint`, `mesh-variant`, `rig-chains`, `brick-export`/`brick-kit`) / `kinearc asset3d` / Blender.
3. **HTML/CSS + SVG Motion (`assets/craft/kinearc-stage-dom.js`):** Use code for **layout, Chromium subpixel editorial typography, animated SVG charts/routes/callouts, UI cards, camera parallax, and smooth `0.55–0.65s` transitions** — never draw human characters, animals, or vehicles out of primitive `ctx.arc` circles or Blender spheres.

### Audio Ladder (All Workflows)
One audio architecture across `narrated`, `footage`, and `music-led`:
1. **BGM:** For custom or beat-locked music, render stems through a VST3 synth (`Surge XT` via `pedalboard`) blended with audited dry one-shots from a local AI model (`local-ai-forge`; weaker machines follow the order in section 3b) and optional `.mid` DAW handoff (`references/song-from-reference.md`, section 3b). For narrated/footage beds, use licensed/CC0 tracks or 2-3 instrument AI BGM via `local-ai-forge` (`kinearc bgm ai`). Use pure-code `kinearc song` as CPU-only fallback.
2. **SFX:** For graphic, UI, pixel, and motion pieces, pair chord-aware VST3 harmonic cues with curated dry physical one-shots. For realistic, talking-head, and 3D pieces, use real recordings (`kinearc sfx library`) or dry AI foley (`local-ai-forge`). Use `kinearc sfx-pack` as CPU-only/retro fallback (`references/sound-effects.md`).
3. **Mix & Master:** Run `kinearc sfx-balance` (3-band frequency carving by default: keeps `<280 Hz` bass untouched at 0 dB ducking while carving `280-3500 Hz` for SFX or speech, plus shared `--room`), then finalize at `-1.0 dBFS` true peak (`pedalboard` limiter or `kinearc audio mix --loudnorm`).

## Shared steps

- Assets, scenes, preview, grade, render and final checks: `references/build-and-check.md`.
- Effects from real recordings, several takes, balance: `references/sound-effects.md`. `kinearc autocue` collects `@cue` directives from scenes.
- After any revision, `kinearc check new.mp4 --previous approved.mp4 --expect <seconds>` shows whether something else changed.
- Interactive workbench: `python scripts/kinearc_ui.py` (live HTML or MP4 comparison, safe zones, loupe, waveform with cue markers, mix, pause trimming, export through `/api/render`).

---

## Guides by step

Load only the guide for the current step:

| Domain / Step | Read |
| :--- | :--- |
| Unified Anti-Slop Rules, 4 Gates, Frame Fill, Asset Ladder & Audio Craft | `references/design-system.md` + `references/anti-ai-slop.md` |
| Director Shot Sheet (Pacing Table, 12-Field Storyboard, Shot Variety & Animation Laws) | `references/director-shot-sheet.md` |
| Motion Craft Taxonomy, 60fps Speed-Graph & Transition Grammar | `references/motion-craft-taxonomy.md` |
| GPU/VRAM Hardware Tiers, Model Selection & 3-Tier Audio Policy | `references/hardware-tiers.md` |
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
| Color Grading, LUT Looks (`assets/craft/kinearc-grade.js`), Halation/Grain, Reference Color Match | `references/grading.md` |
| Interactive Scroll/Web Timelines & Ad Craft | `references/web-interactive.md`, `references/ad-craft.md` |
| Optional External Engines | `references/remotion.md`, `references/motion-canvas.md`, `references/manim.md`, `references/ffmpeg.md` |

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

---

## Mandatory Cloning & Broadcast Invariants

1. **Zero Jitter & Plateau Locking (Cloning):** Lock resting coordinates to `HOLD_PLATEAU` windows from `track_objects.py`, anchor child icons to parent container edges, apply full measured `bop_scale_ratio`, and use directional SVG shutter blur driven by instantaneous velocity.
2. **100% Deterministic Time:** Every scene drives all transforms exclusively from `window.kinearc.seek(t)` / `renderAt(t)` (never wall-clock timers).
3. **4K Scaling Without Rewriting Layout:** Author at logical `1080×1920` or `1920×1080` and render sharp 4K via `--scale 2` (`?scale=2`).
