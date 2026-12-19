# Changelog

All notable changes to `kinearc` are documented in this file.

## Unreleased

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
