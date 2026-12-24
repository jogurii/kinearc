---
name: kinearc
description: Deterministic programmatic 4K 60fps video production, anti-AI-slop editorial motion graphics, talking-head/hybrid editing, and 1:1 CV video cloning toolkit (`kinearc` v5.5). Pairs an owner-approved 4-phase workflow (Hardware-Aware Brief/Manifest -> Real Assets & Gate 2 Option Board -> Voice-First Audio Audition & Live Interactive Preview -> Render & Gate 4 Review) with Chromium WebCodecs/CDP rendering (`engine/render.mjs`), HTML/CSS+SVG motion, voice-envelope lip-sync puppets (`kinearc-puppet.js`), cinematic anti-flicker Three.js cameras (`kinearc-camera.js`), 5-stage CV motion capture, script-aligned captions (`captions`), sprite anchor normalization (`sprite-prep`), reusable asset cataloging (`catalog`), color grading with shared .cube LUT looks (`grade`), local ComfyUI/3D/audio bridges (`comfy`, `forge3d`, `voice`, `bgm`, `sfx`), and an interactive 60fps Workbench (`scripts/kinearc_ui.py`).
---

# `kinearc` (v5.5) — Anti-Slop 4K Video Production, Hybrid Editing & 1:1 Motion Cloning

`kinearc` is a deterministic video engineering and motion-cloning skill built around **zero external npm dependencies** and **strict human-craft discipline**. It handles:
1. **New Video & Explainer Production (9:16 & 16:9 up to 4K 60fps):** Editorial UI/data stories, illustrated cutout explainers, talking-head clippers, hybrid face+code tutorials, and real-`.glb` 3D breakdowns/maps.
2. **1:1 Video Cloning & Reference DNA Extraction:** Measures exact trajectories, palettes, cuts, and audio spectrum from reference clips (`scripts/extract_full_motion.py`, `track_objects.py`, `measure_shapes_colors.py`, `extract_audio_style.py`) to either rebuild 1:1 editable code or generate a measured `STYLE.md` profile for new videos.
3. **Interactive Visual & Audio Workbench (`scripts/kinearc_ui.py`):** Dual Live-HTML / MP4 Diff stage, platform Safe Zones (`HUD: TikTok / Reels / Shorts`), `2×` optical loupe, real audio waveform + SFX/Cut markers, audio mix & pause trimming, and one-click `1080p` / `4K 60fps` exports via `/api/render` (powered by the `v3.0` WebCodecs/CDP engine `engine/render.mjs`).

---

## Core Discipline: The Owner Picks Every Creative Choice

Never rush from a prompt straight into a finished full-length render. `kinearc` produces **options**; the owner picks every creative decision across **4 gates**. A new video uses all four. A small revision, a test shot, or a new version of an approved video uses only the gates listed under "Match the gates to the job" in `references/design-system.md`:

- **Gate 1 — Brief, Storyboard, Style & Manifest Lock:** Write `BRIEF.md`, `STYLE.md`, `STORYBOARD.md`, and initialize `design-manifest.json` (`kinearc manifest init <dir> --style <profile> --title "..."`). Load **exactly ONE** style profile from `references/styles/`. Follow **Consistency First**: lock one palette, font family, camera/lighting rig, and material family in `design-manifest.json` before coding scenes.
- **Gate 2 — Style Frames & Interactive Mix Board (Not a Full Video):** Render 2–3 single-frame hero stills (`kinearc stills`) with 2–3 LUT options and present them on an interactive mix board (`kinearc board build <spec.json> --out out/gate2-board.html`) with live "Your Mix" and Copy Picks. Lock approved picks into `design-manifest.json` (`kinearc manifest lock`).
- **Gate 3 — Interactive Audio Audition:** Present Voice, BGM, and SFX takes on an interactive listening board (`kinearc media sfx-audition` / `kinearc sfx board`, Keep/Maybe/No) before mixing into the final video. Never sneak silent placeholders or mismatched cartoon SFX into the final cut.
- **Gate 4 — Final Review Board:** before calling a video done, build a side-by-side Approved-vs-Final board (`kinearc board build` with `before_img`/`after_img`) showing approved style frames next to the same moments of the final render, plus the checks table (audit, streams, LUFS/true peak, safe zones) and what was not verified. How to run the gates and long-project handoff/checkpoints: `references/design-system.md`.

### Asset Sourcing Ladder (Zero Primitive Code Slop)
Stop at the first rung that produces an authentic, cohesive asset:
1. **Real / Curated:** User talking-head video, real voice recordings, authentic SVG logos/icons, CC0 illustrations, Sonniss GDC foley (`kinearc sfx library ... auto`).
2. **Generated Media + Clean Prep:** Cohesive 2D illustrations via local ComfyUI (`kinearc comfy run <workflow> --out <dir> --prompt "..."`, auto-unloads VRAM) cleaned with `kinearc media cutout in.png out.png --outline 0 --no-shadow` (CIE Lab flood-fill + edge despill) and animated via `mountPuppetLayer()`, OR real `.glb` 3D props via `kinearc forge3d` (multi-view `sheet-split` + `views-to-3d`, `mesh-clean`, `mesh-paint`, `mesh-variant`, `rig-chains`, `brick-export`/`brick-kit`) / `kinearc asset3d` / Blender.
3. **HTML/CSS + SVG Motion (`assets/craft/kinearc-stage-dom.js`):** Use code for **layout, Chromium subpixel editorial typography, animated SVG charts/routes/callouts, UI cards, camera parallax, and smooth `0.55–0.65s` transitions** — never draw human characters, animals, or vehicles out of primitive `ctx.arc` circles or Blender spheres.

---

## 4-Phase Production Flow

### Phase 0: Intent, Reference Measurement & Brief (Gate 1)
- **Check environment & GPU/VRAM tier once:** `python scripts/kinearc_cli.py doctor --strict` (automatically classifies the machine into Tier 0 CPU / Tier 1 6-8GB / Tier 2 12-16GB / Tier 3 24GB+ VRAM; see `references/hardware-tiers.md` for recommended local vs cloud models per tier).
- **Cloning or matching a reference clip?** Run CV & audio analysis first (`references/video-cloning.md`):
  `extract_full_motion.py` → `track_objects.py` → `measure_shapes_colors.py` → `extract_audio_style.py` → write measured numbers into `STYLE.md`.
- **Borrowing visual taste from a website, poster, UI screenshot, or video (not 1:1 CV cloning)?** Optionally run `extract-taste` (and `refine-taste` for owner iterations in the browser) to measure exact palette shares, type scale, radii, and timing into `taste/<slug>/` before locking `STYLE.md`.
- **Creating a new video?** Pick **one** profile from `references/styles/` and a pacing mode (`human-explainer`, `fast-shorts`, or `cinematic`):
  - `references/styles/editorial-ui-data.md` — Swiss/Neo-Brutalist UI, charts & data stories
  - `references/styles/illustrated-explainer.md` — Real PNG/SVG illustrations + 60fps lip-synced cutout puppet
  - `references/styles/clipper-talking-head.md` — Real 9:16 speaker footage + clean drop-shadow captions (`kinearc face`)
  - `references/styles/hybrid-face-coded.md` — Real speaker footage + floating/fullscreen coded UI cutaways (`kinearc face --mode hybrid`)
  - `references/styles/3d-breakdown-and-map.md` — Real `.glb` exploded hardware teardowns & cartographic route maps
  - `references/styles/brick-diorama-3d.md` — Procedural beveled brick/toy-diorama 3D sets & characters (`kinearc forge3d brick-export` / `brick-kit`)
  - `references/styles/pixel-retro-animated.md` — Crisp animated pixel-art scenes + rotatable fake-3D `sprite-stacking` props
- Write `BRIEF.md`, `STYLE.md`, and a complete 12-field **Director Shot Sheet** in `STORYBOARD.md` (`references/director-shot-sheet.md` — locks camera presets, blocking/actions, secondary life/cameo reactions, lighting arc, evidence inserts, exit transitions, SFX cues, and No-Repeat shot variety before coding) and confirm with the owner (**Gate 1**). When creative choices are open (hook angle, visual metaphor, title, palette, pacing twist), run the `antialgorithm` skill first (including its `moves.py` anti-repeat check) so the concept avoids generic AI explainer defaults.

### Phase 1: Assets & Style Frames (Gate 2)
- **AI media list (only with the optional `local-ai-forge` skill):** When the video needs several AI voices, sounds, pictures, 3D models or clips, note each one in `ai-assets.json` in the project while planning, and make them together (`references/asset-list.md` in that skill). Narration goes first: approve it before scene lengths are set in Phase 2. Without that skill, source the media the usual way.
- Gather or prep real visual assets following the Asset Sourcing Ladder (`kinearc media cutout`, `kinearc face prepare`, `kinearc asset3d`, or Blender `--eevee`).
- Render 2–3 single-frame hero stills (`python scripts/kinearc_cli.py stills --scene kinearc.project.json --times 2.0 --out_dir out/styleframes`) and visually inspect them. Confirm the winning look with the owner (**Gate 2**). When the look is open, render the same frames with 2–3 grades from `assets/looks/` (or a `grade match` against the reference) and let the owner pick the grade as its own layer (`references/grading.md`).

### Phase 2: Voice-First Audio, BGM & Scene-Matched SFX (Gate 3)
- **Narration (Hero at `-14 LUFS`):** Use user recordings, optional personal voice profiles stored outside Git in `~/.kinearc/voices/` (`kinearc voice profile save|add-mood` -> `profile:<name>:<mood>`; cloning uses the optional `chatterbox` engine and suits English; keep reference clips 5-8s raw/un-denoised and clean output with `--voice-polish`), Gemini TTS (`--engine gemini`), or calm Edge TTS (`rate: "-1%"`, `beat_gap: 0.34-0.40s`). Compile via `kinearc storyboard compile` to emit `words.json`, `captions.json`, `timeline.json`, and 60fps `voice_envelope.json`. **Never render raw ASR/Whisper text directly on screen:** run `kinearc captions --script script.txt --asr words.json --out captions_clean.json` to map the clean human-edited script onto word timestamps with balanced 2-line chunks.
- **BGM (2-3 Instrument Rule, Adaptive by Hardware Tier):** Generate bespoke instrumental tracks via `kinearc bgm ai` (strictly 2-3 instruments with distinct roles; `--where pc` or `--where colab`, through the optional `local-ai-forge` skill) or verified real/CC0 audio. Snap to true musical bar boundaries via `kinearc media sfx-loop raw.wav bgm_loop.wav --bpm <B> --bars <N> --preview`.
- **SFX Strictly Below Voice & Visually Motivated ("See it -> Hear it"):** Follow the 3-Tier Audio Sourcing Policy (`references/hardware-tiers.md`): (1) Real recorded foley from Sonniss GDC (`kinearc sfx library ... auto`), (2) Local AI foley via the optional `local-ai-forge` skill (`kinearc sfx batch --mode tier2` on this PC, `--mode colab` on a Colab GPU) for dry tactile foley (avoid AI vocal laughs/sighs or shrill chimes), or (3) Upgraded physical-model procedural synth (`kinearc sfx-pack`, modal resonators + Karplus-Strong — never raw sine-wave beeps) for Tier 0 CPU-only machines, UI micro-clicks, or retro/stylized cues. Every SFX cue must be motivated by a visible on-screen action or cut; keep room ambience beds whisper-quiet (`0.04-0.05` / ~`-30 dB`). Emit `cues.json` directly from scene `@cue` directives (`kinearc_cli.py autocue`). For voice-led explainers keep `sfx_duck: true`, `sfx_vol: 0.65-0.75`, and individual cues `0.16-0.26`; for music-driven promos/tutorials without narration use `bgm_vol: 0.60-0.65` with punchy foreground foley cues (`0.82-1.15`). Pad `+1.5-1.8s` outro tail with `--fade_out`, and present an interactive audition page (`kinearc media sfx-audition` / `kinearc sfx board`) for owner picks (**Gate 3**).

### Phase 3: Scene Build, Live Interactive Preview, Mode-Aware QA & 4K Render
- Author deterministic `window.kinearc.seek(t)` scenes using `assets/craft/kinearc-stage-dom.js` (crisp HTML/CSS/SVG typography), `assets/craft/kinearc-camera.js` (cinematic Three.js shot presets + anti-flicker floor/shadow/z-fighting guards), `assets/craft/kinearc-puppet.js` (voice-envelope 4-state lip-sync talking portraits, natural blinks, emotion beats, and multi-frame velocity-gated sprites), `kinearc-explainer2d.js`, `kinearc-gl3d.js`, or `kinearc-glb3d.js`. Place standalone master scenes at the project root (`showreel.html`, `tutorial.html`) with `./` asset paths so `kinearc stills` and `kinearc render` share the exact same HTTP root, and explicitly `await Promise.all([document.fonts.load(...)])` before `document.fonts.ready` so Canvas `@font-face` text never falls back to system serif. For `<script type="module">` scenes that use top-level `await`, pre-declare `window.ready = new Promise(...)` synchronously in a plain `<script>` first (`references/kinearc-engine.md`). For multi-frame character sheets, normalize head-centroid X and foot-baseline Y with `kinearc sprite-prep` and index reusable brand assets via `kinearc catalog scan`. Keep all copy inside `9:16` safe zone `x: [72..930]`, `y: [220..1560]` with anti-pill `editorial-clean` captions.
- **Pre-Render Live Interactive Preview & QA Gate (Before Slow 60fps MP4 Render):**
  1. Mix a fast audio-only preview track in ~3 seconds (`python scripts/kinearc_cli.py audio mix --voice vo.wav --bgm bgm.wav --sfx cues.json --duration <T> --loudnorm --out preview_audio.mp3`).
  2. Build an interactive live preview player (`python scripts/kinearc_cli.py preview --scene scene.html --duration <T> --audio preview_audio.mp3 --shots shots.json --out preview_live.html`) and serve over `http`. Review motion, staging, transitions, audio sync, and **360px Phone Check** legibility in real time before committing to a full MP4 render.
  3. Render 1 still per scene plus transition strips (`kinearc stills`, 4-6 frames across every cut/whip/slam) and inspect every frame directly for overlap, contrast, motion-blur continuity, and platform HUD clearance.
  4. Run `python scripts/kinearc_cli.py audit --timeline timeline.json --profile human-explainer` (or `fast-shorts` / `cinematic`). Shots of one scene share a `scene_id`; limits are in the pacing table in `references/director-shot-sheet.md`.
- **Grade:** Three.js scenes grade in the browser through `assets/craft/kinearc-grade.js` before encode. DOM scenes, footage and Blender plates grade after render with `python scripts/kinearc_cli.py grade apply <look.json> in.mp4 out.mp4`. Both read the same `.cube`.
- **Final Render & Packaging:**
  - `python scripts/kinearc_cli.py render --project kinearc.project.json --out out/final.mp4 [--scale 2] --json-progress` (WebCodecs/CDP 1080p/4K 60fps + automatic voice-first `audio_mix.py` muxing with `--voice-polish --sfx-duck --loudnorm`).
  - Prove the narration survived the mix: `python scripts/kinearc_cli.py speech-check --video out/final.mp4 --script script.txt --lang <id|en>`.
  - Verify final streams & loudness (`ffprobe` + `ebur128`, target `-14 LUFS`, True Peak `<= -1.0 dBFS`), generate grid-safe cover (`kinearc cover`) and multi-platform copy (`kinearc publish`).
  - **External NLE / After Effects Captions:** If the owner wants unburned captions to edit in After Effects instead of `kinearc`'s baked `editorial-clean` captions, hand `words.json` to the `captions` skill to render separate `captions_green.mp4` / `captions_alpha.mov` clips with Shorts safe-zone ink checks.

---

## Reference Guides & Domain Routing (`references/`)

Load **only** the guide that owns your current step:

| Domain / Step | Read |
| :--- | :--- |
| Unified Anti-Slop Rules, 4 Gates, Frame Fill, Asset Ladder & Audio Craft | `references/design-system.md` + `references/anti-ai-slop.md` |
| Director Shot Sheet (Pacing Table, 12-Field Storyboard, Shot Variety & Animation Laws) | `references/director-shot-sheet.md` |
| Motion Craft Taxonomy, 60fps Speed-Graph & Transition Grammar | `references/motion-craft-taxonomy.md` |
| GPU/VRAM Hardware Tiers, Model Selection & 3-Tier Audio Policy | `references/hardware-tiers.md` |
| Modular Visual Style Profiles (load 1 per project) | `references/styles/*.md` |
| Native WebCodecs/CDP 4K Engine & `kinearc_cli.py` | `references/kinearc-engine.md` |
| Shorts, Optional Local AI, Voice Engines, AI Music & Auto-Dub | `references/shorts-pipeline.md` |
| 1:1 Video-to-Code CV Motion Cloning (`extract` / `track` / `verify`) | `references/video-cloning.md` |
| Audio Mixing, Sidechain Ducking & Screen Footage | `references/audio-and-footage.md` |
| Live Trend Research & Viral Reference Deconstruction | `references/trend-research.md` |
| 3D Scenes (WebGL2 / Three.js / Headless Blender), cinematic Three.js shots | `references/3d.md` |
| Color Grading, LUT Looks, Halation/Grain, Reference Color Match | `references/grading.md` |
| Interactive Scroll/Web Timelines & Ad Craft | `references/web-interactive.md`, `references/ad-craft.md` |
| Optional External Engines | `references/remotion.md`, `references/motion-canvas.md`, `references/manim.md`, `references/ffmpeg.md` |

## Cross-Skill Handoffs (Avoid Overlap)

Use these companion skills when a step or format belongs to them instead of rebuilding it inside `kinearc`:

| Need | Skill |
| :--- | :--- |
| Anti-cliche hooks, concepts, titles, visual metaphors (Gate 1) | `antialgorithm` |
| Narrative script beats, dialogue, and scene pacing | `screenplay-and-scene-writing` (then `humanizer` for EN or `anti-ai-writer` for ID prose polish) |
| Film-director shot list, lens grammar, and AI video prompts | `shot-director` |
| Easing curves, choreography, and Disney motion principles | `motion-design` |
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
