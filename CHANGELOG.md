# Changelog

All notable changes to `kinearc` are documented in this file.

## v5.5.0 — 2026-12-21

### Hardware-Aware Model Tiering, Anti-Flicker 3D Cameras, Lip-Sync Puppets & Asset Catalog
- Upgraded `scripts/kinearc_cli.py` (`kinearc doctor`): auto-detects GPU name & VRAM via `nvidia-smi` (with CPU-only fallback) and classifies the host into **Tier 0 (CPU/<=4GB)**, **Tier 1 (6-8GB)**, **Tier 2 (12-16GB)**, or **Tier 3 (24GB+)** with tailored model & audio recommendations (`references/hardware-tiers.md`).
- Updated audio sourcing policy to a flexible **3-Tier Audio Ladder**: Real Foley (Tier 1) -> Local AI Audio (Tier 2) -> Upgraded Physical-Model Synth (`kinearc sfx-pack`, Tier 3 for CPU-only machines, UI micro-clicks, and stylized retro cues; raw sine-wave beep slop remains banned).
- Added `assets/craft/kinearc-camera.js`: deterministic cinematic Three.js shot presets (`establishingDolly`, `overTheShoulder`, `slowPushIn`, `rackFocusCut`, `povInsert`, `whipPan`, `subtleHandheld`) plus anti-flicker floor mipmap/anisotropy (`applyFloorAntiFlicker`), shadow acne bias (`configureCleanShadowLight`), and coplanar `polygonOffset` (`preventZFighting`).
- Added `assets/craft/kinearc-puppet.js`: 60fps `voice_envelope.json`-driven 4-state talking portrait lip-sync (`closed`/`half`/`open`/`wide`), natural deterministic eye blinks, emotion beat switching, and velocity-gated multi-frame sprite selection.
- Added `scripts/catalog_forge.py` (`kinearc catalog scan`): scans reusable brand/project audio, sprites, 3D models, fonts, and UI modules into `CATALOG.md`, `CATALOG.json`, and an interactive HTML browser with inline audio players.
- Added `--engine gemini` (Gemini 3.8 Flash TTS `gemini-3.8-flash-tts` REST integration with `--voice Puck` / prebuilt voices, optional `--style` delivery guidance, and `GEMINI_API_KEY` from env or `~/.kinearc/.env`) to `scripts/voice_engine.py`.
- Added **Alignment Grid** overlay (rule-of-thirds + horizon guide) to `scripts/live_preview.py` for instant 2D-in-3D staging checks.

## v5.4.0 — 2026-12-21

### Pre-Render Live Preview, Clean Captions, Sprite Prep & Broadcast True-Peak Guard
- Added `scripts/live_preview.py` (`kinearc preview`): zero-wait interactive browser player synced to fast audio-only preview tracks via `window.kinearc.seek(t)`, with Play/Pause, single-frame step, timeline scrubber, shot jump buttons, 9:16 safe-zone overlay, and a 360px Phone Check readability mode.
- Added `scripts/align_captions.py` (`kinearc captions`): aligns clean human-edited script text onto ASR/Whisper word timestamps via `SequenceMatcher` + linear interpolation and outputs balanced 2-line sentence-clean chunks so ASR typos and broken hyphens never appear on screen.
- Added `scripts/sprite_prep.py` (`kinearc sprite-prep`): chroma-key edge despill, vertical-projection pose isolation, and head-centroid X / foot-baseline Y anchor normalization so multi-frame 2D-in-3D sprites never twitch or squash.
- Upgraded `scripts/audio_mix.py`: added `--duration` and `.mp3` support for ~3-second audio-only preview mixes, plus a `-1.72 dBFS` (`limit=0.82`) brickwall `alimiter` after `loudnorm` so 320kbps AAC renders stay strictly `<= -1.0 dBFS` True Peak on the first pass.
- Fixed JS newline-escape bug in `scripts/board_forge.py` (`lines.join('\\n')`).
- Updated `SKILL.md` and `references/` (`kinearc-engine.md`, `anti-ai-slop.md`, `styles/pixel-retro-animated.md`, `audio-and-footage.md`) with synchronous `window.ready` pre-declaration for ES modules, single-canvas direct capture fast path, true dual-frame `bufA`/`bufB` transitions, HD-2D full-res `antialias: true` + `NearestFilter` staging, "See it -> Hear it" SFX motivation, and 360px mobile readability standards.

## Unreleased

- Added the `voxcpm` voice engine: clones a reference clip in Indonesian and English through the optional `local-ai-forge` skill, on the PC or on Colab (`--where colab`). `profile save --engine auto` picks it when that skill is installed.
- `kinearc doctor` and `references/hardware-tiers.md` recommend current local models for each GPU size.
- Graphics over footage no longer stall for several frames at the moment they cover the whole picture.
- `kinearc --help` and `references/index.md` list the commands by job. No command was removed or renamed.
- Added `kinearc layers` and `references/artcraft.md`: an optional way to finish a piece in the ArtCraft apps, with every asset, clip and sound track as its own editable file. `doctor` shows which apps are installed.
- Added a `rough` step to the music-led workflow: the owner approves the whole piece as a moving draft before the first full render, and `kinearc next` prints the motion guides with it.
- **Changed:** the music-led film needs the owner's words before it counts as done, and each full render waits for the owner's answer to the one before (`kinearc next --done film --pick`, `--reject`, `--fix`).
- Added `kinearc next`: shows the one step a project needs now with its part of the guide, and records what the owner approved.
- **Changed:** `kinearc render` refuses a full render until the steps before the film are approved. Use `--draft` for a half-size draft, or `--no-workflow "reason"` for tests, examples and existing scripts.
- `manifest init` no longer needs `--style`, so a project can start before its look is chosen.
- Shortened `SKILL.md` and `README.md`. The list of guides moved to `references/index.md`, and the sources for pictures and sound to `references/sourcing.md`.
- Added `assets/craft/kinearc-soft3d.js` and `references/soft-3d.md`: rubber-like 3D objects that melt into each other, with soft shadows, lamps and motion blur.
- The `music-led` guide now asks for the song style before a song is made and lists the order that keeps rejected rounds low.
- Added `kinearc song-check`: every part of a song names its sources, and skipping the main way needs a written reason. `kinearc check` for `music-led` fails when `--hits` is given without `--song-sources`.
- Corrected the song guide: a full pitch bend in Surge XT moved 2 semitones in our setup, not 12.
- `kinearc sfx-hybrid` builds effects from synth notes in the chords of the song, dry recordings and grains.
- `kinearc beat-sync` now looks for sharp changes in small parts of the picture and compares hits with the moments between them. The old measure, motion of the whole frame, could not tell a hit from a random moment. `kinearc check` fails below a `match` of 0.65.
- `kinearc shots` now fails on hard cuts (more than one per ten seconds, unless the plan says `"cuts": "hard"`) and on plans with shots under 1.4 s on average. Added `assets/craft/kinearc-flow.js` and `references/flowing-transitions.md` for shot changes without cuts, and `assets/craft/kinearc-dots.js` for pictures that are rebuilt from the same dots.
- Added `kinearc animatic`: renders several storyboards as grey-shape videos over one song, checks them and puts them side by side (`references/animatic.md`).
- Added `assets/craft/kinearc-morph.js` with five beat-locked hero transformations, a guide in `references/hero-morphs.md` and a clip in `examples/hero-morphs/`.
### Renderer leaves no browser folders behind
- The renderer waits for the browser to close, forces it after a few seconds, and removes its temporary folder until it stays gone. Before, a browser child that was still shutting down could write the folder back, which also made one Linux test fail now and then. If a folder cannot be removed, its path is printed.

### Storyboard check for music-led pieces
- `kinearc shots shot_plan.json` rejects a plan whose hero keeps one job, whose neighbouring shots share framing and job, or whose hero is too thin to see. With `--video` it compares the shots on screen, so a change that exists only in the wording fails, and writes `shots.png` with all shots side by side.
- `kinearc check` takes `--shots` and lists the storyboard under `not_checked` for `music-led` when it is missing.

### Steadier effects over music
- `sfx-balance` gives all cues of one sound a shared level (at most 3 dB of movement) and keeps `main` hits at least 5 dB above the other effects. Before, each cue was set alone, so the same sound could jump by more than 20 dB and main hits stopped at the same ceiling as small ones. Existing mixes will sound different when rebuilt.
- `clearance_db` and `still_covered` are measured against the carved song in the finished mix, so they now react to `--level`. Cues carry `covered`.
- `sfx check` and `kinearc check` fail when the music covers an effect, and say so when they were given cues without a measured balance.
- `from_recordings` in the check output is now `source_known`: it only says that `bank.json` names a source.

### Neutral names
- Themes and comments describe the look instead of naming a creator or channel. The overlay themes are now `ink-editorial`, `ink-gallery` and `editorial-highlight`; timelines saved with the earlier names render the same picture. A test keeps such names out.

### Four workflows
- `SKILL.md` is now a short entry: choose a workflow by what sets the timing (`narrated`, `footage`, `music-led`, `clone-study`), then one look. The steps moved to `references/workflows/`, `references/build-and-check.md` and `references/sound-effects.md`.
- `kinearc manifest init --workflow` stores the choice and refuses looks that do not fit. Older manifests and `--style` alone keep working. `kinearc manifest workflows` lists guides, looks and checks.
- `kinearc check` runs the final checks of the workflow in one command and lists the ones it had no input for.
- `kinearc check --previous approved.mp4 --expect 3-5` and `micro-audit --expect` fail when a revision changed anything outside the given seconds.
- `kinearc sfx build` makes effects from recordings: layers, several different takes, tuning to a note, and a record of every source. `kinearc sfx check` finds repeated takes and missing, silent, clipped or cut-off files.
- `sfx-balance` takes `--voice` and `--song_vol`, so narrated videos get levels relative to speech, and puts effects in one shared room.

### From a reference to an original piece
- `kinearc micro-audit` compares a clone with its reference on every frame in 24 px cells and reports missing parts, movement that is not followed and blur differences. `--loupe` shows one spot frame by frame.
- `kinearc ear` maps a song (tempo, hits, loudness curve), reads bass and melody notes, measures audible differences, makes a blind listening page with control questions and flags songs whose notes are too close to a reference.
- `kinearc song` renders a JSON score with code-made instruments and writes stems and `hits.json` for the animation.
- `kinearc sfx-balance` sets each effect against the song and mixes both.
- `kinearc beat-sync` lists hits without visible movement, frozen frames and the loop seam.
- New guides: `references/reference-to-original.md` and `references/song-from-reference.md`. `references/kinearc-engine.md` explains motion blur from sub-frames.

### Voice and 3D without local AI
- Removed the `f5` voice engine. Both F5-TTS checkpoints it used are CC BY-NC, so their output cannot go in monetized videos. Saved profiles that name `f5` need `"engine": "chatterbox"` in their `profile.json`, or a new `voice profile save`.
- `voice profile save --engine auto` picks `chatterbox` when a reference clip is given and `edge` otherwise. `--ref-text` is gone from `voice speak` and `storyboard dub`, since no engine reads it.
- `storyboard compile` and `dub` accept `--engine gemini`.
- Security: the workbench refuses requests from other websites. Before, any open web page could start a render or edit notes while the workbench ran.
- Security: the Gemini key is sent in a request header, no longer in the web address, so it cannot end up in an error message or a log.
- `voice speak --engine gemini` reports the Gemini voice it used. Before, it named an Edge voice.
- `edge-tts` is now in `requirements.txt`. The default voice needed it, so narration failed on a fresh install. A dropped Edge connection is now retried twice.
- `comfy` looks for workflows in `~/.kinearc/workflows`, or in `KINEARC_COMFY_WORKFLOWS` (environment or `~/.kinearc/.env`).
- `asset3d from-image` no longer lists a Hunyuan3D backend that was never wired up, and says what to use when TripoSR is not installed.

### AI music and sound effects moved to local-ai-forge
- `kinearc bgm ai`, `kinearc sfx batch` and `kinearc ai sfx-ai` now call the optional local-ai-forge skill through `scripts/local_ai_forge.py`. Stable Audio Open and ACE-Step code is gone.
- New: `bgm ai --where pc|colab` and `sfx batch --mode colab`. Removed: `bgm ai --backend`, `--steps`.
- A failed AI run stops with the reason. It no longer switches to another model.

### Lessons from a finished narrated short
- New `speech-check` command (`scripts/speech_check.py`) transcribes the finished video and fails when scripted words are missing or covered by music and effects.
- Fixed `voice speak --engine gemini --style`: the style now travels as speech metadata. Before, it was part of the prompt and could be read aloud.
- `references/audio-and-footage.md` covers balancing effects against narration, phone speakers, shared reverb, beat-aligned cuts and music licenses.
- `references/shorts-pipeline.md` covers the first 20 seconds, the upload package and when to read results.
- `references/styles/pixel-retro-animated.md` covers talking sprites inside the scene and sprite sheets from image models.

### One source for pacing, frame fill and gates
- `kinearc audit` now separates scenes from shots. Beats that share a `scene_id` count as one scene for `RUSHED_PACING`, and storyboards with camera data get a longest-shot limit per profile (3, 6 or 10 seconds). A storyboard that follows the Director Shot Sheet no longer fails its own audit.
- Fixed the safe-zone check, which only looked at the last beat of videos over 35 seconds. It now checks every beat, on vertical videos only.
- Pacing numbers live in `references/director-shot-sheet.md` and frame-fill numbers in `references/design-system.md`. Other guides point there.
- Small revisions, test shots and new versions of an approved video no longer go through all four gates.
- `tests/test_guidance_consistency.py` fails if the pacing table and the audit disagree, or if a guide brings back an old gate count or frame-fill number.

### Color grading with shared LUT looks
- `assets/craft/kinearc-grade.js` is a finishing pass for Three.js scenes. It takes the linear HDR frame after motion-blur accumulation and applies chromatic aberration, halation, ACES tone mapping, a 3D LUT (`.cube`), vignette, per-frame grain and dither. Three.js comes from the scene's import map and is not bundled.
- New `grade` subcommand (`scripts/grade_forge.py`): `build` bakes a look JSON into a 33³ `.cube`, `apply` grades any MP4 or PNG with FFmpeg `lut3d`, `match` builds a LUT that moves a render toward a reference video's CIELAB mean and spread, `stats` reports those numbers, `selftest` checks the math.
- Four original looks in `assets/looks/`: `netral`, `kabut-dingin`, `bleach-bypass`, `film-hangat`.
- `references/grading.md` covers the look format, the browser pass, picking a grade at Gate 2, reference matching and the verification checks. `references/3d.md` gains section 2b: a cinematic Three.js shot with sub-frame motion blur, a blurred wet-road reflector, fog and a car rig.
- Measured on a 1080×1920 test shot: the browser and FFmpeg paths agree to about 51 dB PSNR, and 150 frames with 10 blur samples each render in about 8 s on an RTX 3060 Ti.

### Fixes
- `kinearc stills` accepts `--width` and `--height`, so 9:16 `.html` scenes no longer render at the 1920×1080 default.

## v5.1.0 — 2026-12-12

### Gate 4 and smoother owner picks
- Added **Gate 4 — Final Review Board**: approved style frames next to the same moments of the final render, a checks table (audit, streams, LUFS / true peak, safe zones) and a "not done or not verified" list before a video is called done.
- `references/design-system.md` now says how to run the gates: a recommendation with a one-line why on every question, one question per layer with a live mix row, never asking twice (picks recorded in `progress.md`), a Copy-picks fallback, serving boards over http, plain speeds and sizes, one active board.
- New section on long projects: the progress ledger with rulings, checkpoints and a handoff note before switching AI/model, repeated mistakes turned into automatic checks, and fresh trend research before design.

## v5.0.0 — 2026-12-03

### Anti-AI-Slop 3-Gate Workflow & Modular Style Profiles
- Rewrote `SKILL.md` around an owner-approved 4-Phase / 3-Gate production workflow: Gate 1 (Brief/Style/Storyboard lock), Gate 2 (2–3 single-frame Style Frames before multi-scene coding), and Gate 3 (interactive Keep/Maybe/No Audio Audition before final mix).
- Consolidated overlapping style guides into `references/design-system.md` + 5 focused style profiles under `references/styles/` (`editorial-ui-data`, `illustrated-explainer`, `clipper-talking-head`, `hybrid-face-coded`, `3d-breakdown-and-map`).
- Added `assets/craft/kinearc-stage-dom.js`: zero-npm HTML/CSS + SVG motion & real-asset puppet runtime (`injectEditorialTheme`, `mountPuppetLayer` for 3-frame `idle`/`talk`/`blink` lip-sync cutouts, `mountCaptionBar`, `mountChartSVG`, `mountCalloutSVG`).

### Media, Audio & Privacy-Safe Personal Voice Cloning
- Upgraded `scripts/media_forge.py` with pure-NumPy auto-BPM musical bar-seam loop search (`sfx-loop --bpm --bars --preview`), CIE Lab flood-fill + edge-despill illustration cutouts (`cutout --outline 0 --no-shadow`), and interactive Keep/Maybe/No + Copy Picks JSON audition boards.
- Upgraded `scripts/audio_mix.py` with `--sfx-duck`, `--sfx_vol`, and enhanced `--voice-polish` (AI-vocoder post-clean: `85Hz–11.2kHz` band, gentle `afftdn`, soft pause noise gate, broadcast EQ/compression).
- Upgraded `scripts/voice_engine.py`: moved default voice profiles outside Git to `~/.kinearc/voices/` (`KINEARC_VOICES_DIR` override), added `--engine auto` (`f5` F5-TTS-INDO-V2 for Indonesian, `chatterbox` `cfg_weight=0.46` for English), engine-aware speed defaults (`0.94` for F5, `1.0` for Chatterbox), and graceful `faster-whisper` timeout/fallback alignment.
- Upgraded `scripts/retention_audit.py` with mode-aware pacing profiles (`--profile human-explainer | fast-shorts | cinematic`) and `RUSHED_PACING` checks.
- Cleaned `scripts/ai_bridge.py` to use portable `KINEARC_AI_DIR` / `~/.kinearc/.env` resolution with zero machine-specific or private repo assumptions.

---

## v4.0.0 — 2026-11-28

- Added full Shorts & Hybrid 3D pipeline: `voice_engine.py` (Edge TTS, Kokoro, F5-TTS, Chatterbox, `faster-whisper`, 60fps `voice_envelope.json`), `storyboard_compiler.py` (`compile` & 1-click `dub`), `sfx_suite.py` (multi-take layering, library search, sound boards), `bgm_forge.py` (procedural + ACE-Step 1.5 / Stable Audio bridge), `face_hybrid_forge.py`, `asset3d_forge.py`, `blender_scene_render.py`, `cover_forge.py`, `publish_pack.py`, `retention_audit.py`, and `trend_radar.py`.
- Added transparent CDP plate overlay (`"plate"` in `kinearc.project.json`) and social HUD safe-zone overlays (`TikTok`, `Reels`, `Shorts`) in `kinearc_ui.py`.

---

## v3.0.0 — 2026-11-18

### Standalone Engine & CLI
- Added zero-dependency Node.js 24+ Headless Chromium WebCodecs/CDP 4K render engine (`engine/package.json`, `engine/browser_find.mjs`, `engine/render.mjs`) with automatic two-tier frame capture (in-page WebCodecs `VideoEncoder` for `<canvas>`/WebGL and automatic CDP PNG-pipe fallback for pure DOM/SVG scenes).
- Added unified cross-platform CLI entrypoint (`scripts/kinearc_cli.py`) supporting `doctor` (`--json`, `--strict`), `render` (`--scale 2`, `--crf`, `--json-progress`), `stills`, and direct passthrough for all CV/audio/UI subcommands.
- Added pre-flight `kinearc.project.json` schema validation (`validate_manifest`) with automatic even-integer dimension clamping for H.264 `yuv420p` and relative audio path resolution.
- Updated `scripts/audio_mix.py` so SFX cue paths inside `cues.json` resolve cleanly relative to `cues.json` or the project folder in addition to CWD.
- Added `references/kinearc-engine.md` documenting `window.kinearc`, `kinearc.project.json`, WebCodecs capture rules, and CLI flags.

### Interactive 60 FPS Workbench UI
- Integrated live server-side rendering via `POST /api/render`, `GET /api/render/<job_id>`, and `POST /api/render/load` hot-swap in `scripts/kinearc_ui.py` with atomic 10-field geometry rollback on invalid loads.
- Added real-time render progress bar and one-click `Open in Stage / Diff` workflow in `scripts/ui/drawer.js` and `scripts/ui/app.js`.
- Added multi-phase `ImageBitmap` background pre-warming cache (`240` frames, `clone` + `ref` + `4x diff`) and synchronous 60Hz playback in `scripts/ui/stage.js` + `scripts/ui/timeline.js`, paired with persistent sequential `cv2.VideoCapture` and LRU frame caches in `scripts/kinearc_ui.py` so all six modes (`Live`, `Clone`, `Side-by-Side`, `Split`, `Onion`, `Diff`) scrub and play smoothly at 60 FPS.
- Added timeline clip range revision annotations (`[ In` / `Out ]` buttons, `I` / `O` shortcuts, `Shift+Drag` on timeline, amber `.timeline-note-range` bars) and right-click (`contextmenu`) deletion on draft markers, saved stage pins/boxes, and timeline range bars in `scripts/ui/annotations.js`.

### Examples & GitHub Packaging
- Added zero-dependency WebGL2 3D + Glassmorphic HUD demo showcase (`examples/kinearc-promo-3d/`) and interactive 5-step tutorial project (`examples/kinearc-tutorial/`) complete with synthesized BGM and beat-synced SFX cues.
- Added one-command cross-platform installer (`install.py`), MIT `LICENSE`, `ROADMAP.md`, `CONTRIBUTING.md`, `SECURITY.md`, and GitHub Actions CI matrix workflow (`.github/workflows/ci.yml`).

---

## v2.0.0 — 2026-11-17

- Built the zero-build modular web workbench UI (`scripts/kinearc_ui.py` + `scripts/ui/{index.html,styles.css,stage.js,timeline.js,annotations.js,drawer.js,app.js}`).
- Added Dual Viewport modes (`Live` iframe + MP4 `Clone`, `Side-by-Side`, `Split`, `Onion`, `4x Diff`), `2x` optical pixel loupe, platform safe-zone overlays (`9:16`, `16:9`, `1:1`, `thirds`), real audio waveform + QA/SFX markers, interactive audio pause-cutting/auto-ducking controls, and `.kinearc_analysis/selection.json` point/box note annotations.

---

## v1.0.0 — 2026-11-17

- Established the `kinearc` identity, clean separation of 1:1 CV motion capture (`scripts/extract_full_motion.py`, `scripts/track_objects.py`, `scripts/measure_shapes_colors.py`, `scripts/verify_motion_diff.py`) and audio finishing (`scripts/audio_mix.py`).
- Added scene cut detection (`scene_cuts.json`, `cuts/`), loop seam MAE auditing (`--check-loop`), `.kinearc_analysis` default output paths, and `tests/` hygiene & unit test suites.
