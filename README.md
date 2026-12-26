<p align="center">
  <img src="assets/promo-demo.webp" width="100%" alt="kinearc v5.5 16:9 Showreel: full-bleed kinetic typography, editorial data story motion, real Three.js PBR desk dolly, code-to-cinema diagonal split-wipe, and clean wordmark lockup" />
</p>

<div align="center">

# `kinearc`

**Programmatic 4K motion graphics, WebGL2 3D, interactive web animation, and 1:1 CV video cloning engine for AI coding agents.**

<code>python install.py --agent all && python scripts/kinearc_cli.py doctor</code>

[Overview](#what-it-does) · [Showcase Examples](#built-in-showcase-examples) · [Install](#install) · [Quick Start](#quick-start) · [Architecture](#how-it-works) · [Docs](#documentation) · [FAQ](#faq) · [Roadmap](ROADMAP.md) · [Changelog](CHANGELOG.md)

[![MIT License](https://img.shields.io/badge/license-MIT-3ad29f?style=flat-square)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776ab?style=flat-square&logo=python&logoColor=white)](scripts/kinearc_cli.py)
[![Node.js 24+](https://img.shields.io/badge/Node.js-24%2B-339933?style=flat-square&logo=nodedotjs&logoColor=white)](engine/package.json)
[![Engine](https://img.shields.io/badge/Engine-WebCodecs_4K_60fps-6c8cff?style=flat-square)](references/kinearc-engine.md)
[![CI](https://img.shields.io/badge/CI-Windows_%26_Linux-191d2b?style=flat-square)](.github/workflows/ci.yml)

</div>

---

Every scene in `kinearc` is deterministic, time-driven code (`window.kinearc.seek(t)`) — zero AI video diffusion drift, zero wall-clock `requestAnimationFrame` jitter, and zero bundler lock-in for native HTML/Canvas/WebGL2 work. Whether you are **reverse-engineering a reference video (`MotionClone` 1:1 CV mode)** or **producing anti-AI-slop 4K 60fps promos, HD-2D pixel worlds, illustrated explainers, talking-head/hybrid edits, and interactive web pages from scratch**, `kinearc v5.5` pairs an owner-approved 4-Gate workflow with automatic GPU/VRAM hardware tiering (`kinearc doctor`), a zero-wait Live Interactive Preview player (`kinearc preview`), script-aligned captions (`kinearc captions`), anti-flicker Three.js camera & lip-sync puppet runtimes (`kinearc-camera.js`, `kinearc-puppet.js`), voice-first audio mastering (`--voice-polish`, `--sfx-duck`, `-14 LUFS`, True Peak `<= -1.0 dBFS`), and a zero-dependency Node.js 24+ headless Chromium WebCodecs exporter (`engine/render.mjs`).

---

## What It Does

* **Four workflows, chosen by what sets the timing:** `narrated` (a voice), `footage` (a recording of a person), `music-led` (a song) and `clone-study` (a reference video). Each has one guide in `references/workflows/`, its own allowed looks and its own final checks (`kinearc manifest workflows`, `kinearc check`).
* **Effects from real recordings:** `kinearc sfx build` layers sounds from your own library, cuts several takes and gives repeated events a different one. You supply the recordings; none are bundled.
* **Owner-Approved 4-Gate Anti-Slop Workflow (`SKILL.md` + `references/design-system.md` + `references/anti-ai-slop.md`):** Never dumps a blind one-shot video. Locks `BRIEF.md` / `STYLE.md` / `STORYBOARD.md` + `design-manifest.json` (Gate 1), previews hero stills & LUT grades on an interactive mix board (`kinearc board`, Gate 2), auditions Voice/BGM/SFX (Gate 3), verifies live timing & `360px` mobile legibility (`kinearc preview`), and compares Approved vs Final side-by-side (Gate 4).
* **Hardware-Aware Model & 3-Tier Audio Policy (`kinearc doctor` + `references/hardware-tiers.md`):** Automatically detects GPU & VRAM (`Tier 0` CPU/<=4GB through `Tier 3` 24GB+) and adapts model recommendations + 3-Tier audio sourcing (Real Foley -> Local AI -> Physical-Model Synth `kinearc sfx-pack`).
* **Zero-Dependency Native 4K WebCodecs Renderer (`engine/render.mjs`, `v3.0` engine) & Craft Runtimes (`assets/craft/`):** Discovers Chrome/Edge/Chromium automatically and encodes `<canvas>`/WebGL2 scenes via `VideoEncoder` (AVC Level 5.2 / VP9) piped directly to FFmpeg, paired with `kinearc-stage-dom.js`, `kinearc-camera.js` (cinematic Three.js presets + anti-flicker floor/shadow/z-fighting guards), `kinearc-puppet.js` (60fps voice-envelope 4-state lip-sync & blinks), and `kinearc-grade.js` (shared `.cube` 3D LUTs).
* **Voice-First Narration, Clean Captions & Broadcast Mastering (`voice_engine.py`, `align_captions.py`, `audio_mix.py`, `sprite_prep.py`, `catalog_forge.py`):** Supports Edge TTS, **Gemini 3.8 Flash TTS (`--engine gemini`, `Puck` + optional `--style`)**, offline Kokoro, and optional GPU voice cloning (`chatterbox`) stored outside Git in `~/.kinearc/voices/`; maps clean human-edited scripts onto ASR timestamps (`kinearc captions`), normalizes multi-frame sprites by head-centroid X & foot-baseline Y (`kinearc sprite-prep`), indexes reusable assets (`kinearc catalog scan`), and enforces `-14 LUFS` with brickwall True Peak `<= -1.0 dBFS`.
* **Full-FPS Computer Vision Cloning (`scripts/`):** Extracts 100% of reference frames (`extract_full_motion.py`), detects hard scene cuts (`scene_cuts.json` + `cuts/`), computes `source_loop_mae` seams, tracks dense Optical Flow & circular motion (`track_objects.py` -> `motionTracks.ts`), measures radii/colors (`measure_shapes_colors.py`), and ranks `worst_frames` MAE errors (`verify_motion_diff.py --check-loop`).
* **Interactive 60 FPS Dual Workbench UI (`scripts/kinearc_ui.py` + `scripts/ui/`):** Inspect live HTML scenes alongside MP4 renders in **6 viewport modes** (`Live`, `Clone`, `Side-by-Side`, `Split`, `Onion`, and `4× MAE Diff`) accelerated by an in-memory multi-phase `ImageBitmap` cache, optical `2×` Pixel Loupe, platform Safe Zones (`9:16`, `16:9`, `1:1`, `Thirds`, `HUD: TikTok / Reels / Shorts`), real audio waveforms, point/box/range annotations, and one-click `/api/render` exports.
* **Multi-Engine Creative Support:** Built-in guides route seamlessly across Native HTML/CSS/SVG & Three.js WebGL (`kinearc_cli.py`), **Remotion + `@remotion/three`**, **Motion Canvas**, **Manim**, **Blender Headless Python (EEVEE / Cycles OPTIX)**, and **GSAP ScrollTrigger / WAAPI**.

---

## Built-In Showcase Examples

Clone the repository and preview or render both widescreen showcases directly ([examples/README.md](examples/README.md)):

<p align="center">
  <img src="assets/tutorial-demo.webp" width="100%" alt="kinearc v5.5 16:9 Visual Quick-Start: 4-beat walkthrough showing kinearc doctor hardware tiering, Gate 2 option board selection, live 360px phone preview, and one-command 4K render" />
</p>

| Example Project | Specs | Highlights | Launch Command |
| :--- | :--- | :--- | :--- |
| **[`examples/kinearc-promo-3d/`](examples/kinearc-promo-3d/)** | `14.0s` · `1920×1080` (`16:9`) & `1080×1920` (`9:16`) · `@ 60fps` | Full-bleed showreel: kinetic typography hook, animated editorial data story, real Three.js PBR desk dolly, code-to-cinema diagonal split-wipe & clean wordmark lockup | `python scripts/kinearc_cli.py ui --project examples/kinearc-promo-3d/kinearc.project.json` |
| **[`examples/kinearc-tutorial/`](examples/kinearc-tutorial/)** | `14.0s` · `1920×1080 @ 60fps` | 4-beat visual quick-start: `kinearc doctor` GPU tiering, Gate 2 option board pick, live `360px` phone preview scrubbing, and `kinearc render --scale 2` 4K output | `python scripts/kinearc_cli.py ui --project examples/kinearc-tutorial/kinearc.project.json` |

Render full-sound MP4s directly (widescreen 1080p/4K for GitHub/web or `9:16` vertical for social):

```bash
# Widescreen Promo & Tutorial (1920x1080 @ 60fps + 48kHz stereo SFX mix)
python scripts/kinearc_cli.py render --project examples/kinearc-promo-3d/kinearc.project.json --out out/kinearc_promo_3d_1080p.mp4 --json-progress
python scripts/kinearc_cli.py render --project examples/kinearc-tutorial/kinearc.project.json --out out/kinearc_tutorial_1080p.mp4 --json-progress

# 4K Widescreen Promo (3840x2160 @ 60fps) & Vertical 9:16 Social Promo (1080x1920 @ 60fps)
python scripts/kinearc_cli.py render --project examples/kinearc-promo-3d/kinearc.project.json --out out/kinearc_promo_3d_4k.mp4 --scale 2 --json-progress
python scripts/kinearc_cli.py render --project examples/kinearc-promo-3d/kinearc.vertical.project.json --out out/kinearc_promo_vertical_1080p.mp4 --json-progress
```

---

## Repository Structure

```text
kinearc/
├── SKILL.md                          # Agent orchestrator & 4-Gate workflow
├── install.py                        # Zero-dep cross-platform installer (--agent, --link, --dry-run)
├── engine/                           # Zero-npm Node 24+ Headless Chromium WebCodecs/CDP 4K renderer
│   ├── package.json                  # ES module manifest (zero external npm dependencies)
│   ├── browser_find.mjs              # Cross-platform Chrome / Edge / Chromium binary discovery
│   ├── remove-dir.mjs                # Removes temporary folders and makes sure they stay gone
│   └── render.mjs                    # Deterministic stills & 4K WebCodecs/CDP + audio mux engine
├── scripts/                          # Unified CLI, CV capture, voice/SFX/media tools & Workbench server
│   ├── kinearc_cli.py                # Unified entrypoint (doctor, stills, render, voice, media, sfx, audit...)
│   ├── kinearc_ui.py                 # 60 FPS Workbench server (/api/frame, /api/render, /api/render/load)
│   ├── voice_engine.py               # Edge TTS / Gemini / Kokoro / optional Chatterbox cloning (~/.kinearc/voices/) + align
│   ├── storyboard_compiler.py        # Voice-first storyboard -> timeline, captions, cues, voice_envelope, manifest
│   ├── media_forge.py                # CIE Lab edge-despill cutout, auto-BPM bar-seam sfx-loop & audition boards
│   ├── local_ai_forge.py             # Link to the optional local-ai-forge skill (AI music and foley, PC or Colab)
│   ├── sfx_suite.py                  # Multi-take SFX batch/layering, library search & Keep/Maybe/No boards
│   ├── retention_audit.py            # Mode-aware pacing & safe-zone QA critic (human-explainer/fast-shorts/cinematic)
│   ├── audio_mix.py                  # Spatial BGM/SFX compositor, --voice-polish, --sfx-duck, -14 LUFS & cut-pauses
│   ├── extract_full_motion.py        # 100% frames, RGB chrono trails, scene_cuts.json & loop MAE
│   ├── track_objects.py              # Zero-jitter Optical Flow, rotation, plateau & particle LUTs
│   ├── measure_shapes_colors.py      # Radial circle/ring profiler, card bop & HEX palette sampler
│   ├── verify_motion_diff.py         # Closed-loop MAE, worst_frames, Flow & --check-loop audit
│   ├── micro_audit.py                # Every frame in 24 px cells: missing parts, unfollowed movement, blur
│   ├── ear_check.py                  # Song map, notes, audible difference, blind listening page, note overlap
│   ├── song_forge.py                 # Song from a JSON score with code-made instruments and hit times
│   ├── animatic.py                   # Renders rough moving versions of several concepts side by side
│   ├── song_sources.py               # Checks what every part of a song is made of
│   ├── shot_check.py                 # Rejects a storyboard with repeated shots or one unchanged hero
│   ├── sfx_balance.py                # Sets a steady level per sound over the song and mixes both
│   ├── project_check.py              # `check`: final checks of the chosen workflow, and what changed since the approved version
│   ├── sfx_craft.py                  # `sfx build` / `sfx check`: layered effects from recordings with several takes
│   ├── beat_sync.py                  # Hits the picture ignores, frozen frames, loop seam
│   ├── auto_cue.py                   # Scene-aware material/mood SFX cue generator (`autocue`)
│   ├── build_sfx_pack.py             # Multi-style modal/waveguide SFX & remaker (`sfx-pack`)
│   ├── extract_audio_style.py        # Universal reference audio analyzer, stem slicer & remaker (`extract-audio`)
│   └── ui/                           # Zero-build browser ES modules (index.html, styles.css, *.js)
├── assets/                           # Bundled SFX pack (`sfx/`), grading looks (`looks/`) & DOM/SVG/WebGL2 runtimes (`craft/`)
├── examples/                         # Offline WebGL2 3D promo, interactive tutorial & shorts showcases
├── references/                       # Workflows (`workflows/`), looks (`styles/`), design system, engine & step guides
├── tests/                            # Pytest unit, API, engine E2E & headless UI test suites
├── .github/workflows/ci.yml          # Windows & Ubuntu CI verification workflow
├── CHANGELOG.md                      # Version release notes (v1.0 -> v5.0)
└── ROADMAP.md                        # Planned capabilities & platform validation ledger
```

---

## Install

### Prerequisites
* **Python `3.9+`** with `opencv-python`, `numpy` and `edge-tts` (`pip install -r requirements.txt`)
* **Node.js `24+`** and **Google Chrome / Microsoft Edge / Chromium** (verified automatically by `doctor`)
* **FFmpeg & FFprobe** on system `PATH`
* **Optional:** Remotion, Motion Canvas, Manim, or Blender for specialized pipelines
* **Optional:** [local-ai-forge](https://github.com/jogurii/local-ai-forge) in a folder next to `kinearc`, for AI music (`kinearc bgm ai`) and foley (`kinearc sfx batch`) on your GPU or on Google Colab

### One-Command Installer

Clone `kinearc` and run `install.py`:

```bash
git clone https://github.com/jogurii/kinearc.git
cd kinearc
python install.py --agent all
```

| Target AI Coding Agent | Command | Destination Path |
| :--- | :--- | :--- |
| **Antigravity** (App & CLI) | `python install.py --agent gemini` | `~/.gemini/config/skills/kinearc` |
| **Kiro** | `python install.py --agent kiro` | `~/.kiro/skills/kinearc` |
| **Claude Code** | `python install.py --agent claude` | `~/.claude/skills/kinearc` |
| **Codex / OpenCode / Gemini CLI / Windsurf / Copilot** | `python install.py --agent agents` | `~/.agents/skills/kinearc` |
| **All Global Agent Folders** | `python install.py --agent all` | All 4 global roots above |
| **Live Development Link** (edits sync immediately) | `python install.py --agent all --link` | Symlinks / Windows junctions |
| **Custom Directory** | `python install.py --skill-dir /path/to/skills` | `<path>/kinearc` |

Verify your machine dependencies anytime:

```bash
python scripts/kinearc_cli.py doctor --strict
```

---

## Quick Start

1. **Preview an included project in the 60 FPS Workbench UI:**
   ```bash
   python scripts/kinearc_cli.py ui --project examples/kinearc-promo-3d/kinearc.project.json
   ```
   * Press **`Space`** to play/pause, **`←` / `→`** (`Shift` for ±10f) to step frames, **`I` / `O`** or **`Shift+Drag`** on the timeline track to mark clip ranges, **left-click / drag** on the stage to pin a point/box, **right-click** any pin/box/range bar to delete it, or press **Export 1080p/4K 60fps** inside **Audio & Out**.
2. **Auto-generate breathable tactile SFX cues, capture stills, or render widescreen/vertical 4K from the CLI:**
   ```bash
   python scripts/kinearc_cli.py autocue --project examples/kinearc-promo-3d/kinearc.project.json --out examples/kinearc-promo-3d/audio/cues.json
   python scripts/kinearc_cli.py stills --scene examples/kinearc-promo-3d/scenes/01_hook_3d_prism.html --out_dir out/stills --times 0.4,1.2,2.0 --scale 2
   python scripts/kinearc_cli.py render --project examples/kinearc-promo-3d/kinearc.project.json --out out/promo_4k.mp4 --scale 2 --json-progress
   python scripts/kinearc_cli.py render --project examples/kinearc-promo-3d/kinearc.vertical.project.json --out out/promo_vertical.mp4 --json-progress
   ```
3. **Clone a reference video 1:1 with Computer Vision:**
   ```bash
   python scripts/kinearc_cli.py extract reference.mp4 --out_dir .kinearc_analysis
   python scripts/kinearc_cli.py ui clone.mp4 --ref reference.mp4 --scene scene.html --out_dir .kinearc_analysis
   ```

---

## How It Works

```text
[1. Input] Reference MP4/Audio/Logos OR Creative Prompt
    │
    ├──► CV Motion Analysis (scripts/extract_full_motion.py + track_objects.py)
    │    └─► 100% frames, scene_cuts.json, RGB trails, Catmull-Rom LUTs
    │
    ├──► Deterministic Code (HTML/Canvas/WebGL2 window.kinearc.seek(t) · Remotion · Manim · Blender)
    │
    ├──► 60 FPS Workbench UI (scripts/kinearc_ui.py + scripts/ui/)
    │    ├─► 6 Modes: Live · Clone · Side-by-Side · Split · Onion · 4× Diff (+ 2× Loupe & Safe Zones)
    │    ├─► Annotations: Point · Box · [In/Out] Clip Range -> .kinearc_analysis/selection.json
    │    └─► Live Jobs: POST /api/render -> progress poll -> POST /api/render/load
    │
    └──► Export Pipeline (scripts/kinearc_cli.py -> engine/render.mjs)
         ├─► Headless Chrome WebCodecs VideoEncoder / CDP PNG Fallback -> per-scene MP4 segments
         └─► FFmpeg concat + scripts/audio_mix.py (auto-duck BGM + SFX + cut-pauses) -> 4K 60fps MP4
```

See [references/kinearc-engine.md](references/kinearc-engine.md) for the full `kinearc.project.json` schema, `?t=` / `?scale=` page contract, and WebGL `preserveDrawingBuffer: true` rules.

---

## Documentation

| Topic | Document |
| :--- | :--- |
| Main Agent Orchestrator & 4-Gate Workflow | [SKILL.md](SKILL.md) |
| Unified Anti-Slop Design System, 4 Gates & Asset Sourcing Ladder | [references/design-system.md](references/design-system.md) |
| Workflows (choose 1 per project) | [narrated](references/workflows/narrated.md) · [footage](references/workflows/footage.md) · [music-led](references/workflows/music-led.md) · [clone-study](references/workflows/clone-study.md) |
| Assets, Scenes, Preview, Render & Final Checks | [references/build-and-check.md](references/build-and-check.md) |
| Sound Effects from Recordings | [references/sound-effects.md](references/sound-effects.md) |
| Modular Style Profiles (load 1 per project) | [editorial-ui-data](references/styles/editorial-ui-data.md) · [illustrated-explainer](references/styles/illustrated-explainer.md) · [clipper-talking-head](references/styles/clipper-talking-head.md) · [hybrid-face-coded](references/styles/hybrid-face-coded.md) · [3d-breakdown-and-map](references/styles/3d-breakdown-and-map.md) |
| WebGL2 Promo Archetypes & Declarative `@cue` Tactile Audio | [references/anti-ai-slop.md](references/anti-ai-slop.md) |
| Native WebCodecs/CDP 4K Engine & `kinearc.project.json` Contract | [references/kinearc-engine.md](references/kinearc-engine.md) |
| Shorts Pipeline, Voice Cloning (`~/.kinearc/voices/`), BGM & Hybrid 3D | [references/shorts-pipeline.md](references/shorts-pipeline.md) |
| 5-Stage 1:1 Video Cloning & Verification Protocol | [references/video-cloning.md](references/video-cloning.md) |
| Original Piece from a Reference | [references/reference-to-original.md](references/reference-to-original.md) |
| Original Song from a Reference | [references/song-from-reference.md](references/song-from-reference.md) |
| Color Grading, `.cube` LUT Looks (`kinearc grade`) & Reference Color Match | [references/grading.md](references/grading.md) |
| Interactive Web Motion (`ScrollTrigger`, WAAPI & `seek(t)`) | [references/web-interactive.md](references/web-interactive.md) |
| Deterministic 3D Workflows (WebGL2/Three, Remotion Three, Manim, Blender) | [references/3d.md](references/3d.md) |
| Ad Direction, Storytelling & Safe Zones | [references/ad-craft.md](references/ad-craft.md) |
| Automated Voice Polish, Ducking, SFX Cues & Pause Cutting | [references/audio-and-footage.md](references/audio-and-footage.md) |
| Live Trend Radar & Viral Reference DNA Analysis | [references/trend-research.md](references/trend-research.md) |
| Engine Playbooks (Remotion, Motion Canvas, Manim, FFmpeg) | [remotion.md](references/remotion.md) · [motion-canvas.md](references/motion-canvas.md) · [manim.md](references/manim.md) · [ffmpeg.md](references/ffmpeg.md) |
| Showcase Examples & Launch Commands | [examples/README.md](examples/README.md) |
| Planned Features & Platform Validation Ledger | [ROADMAP.md](ROADMAP.md) |
| Version History | [CHANGELOG.md](CHANGELOG.md) |
| Contribution Rules & Security Reporting | [CONTRIBUTING.md](CONTRIBUTING.md) · [SECURITY.md](SECURITY.md) |

---

## FAQ

<details><summary><strong>Does kinearc rely on AI video/image diffusion models?</strong></summary>

<br>

> No. Every frame is generated deterministically from code authored in HTML/Canvas/WebGL2, React/Remotion, Motion Canvas, Manim, or Blender, and verified pixel-by-pixel against references using OpenCV computer vision and headless Chromium WebCodecs capture.

</details>

<details><summary><strong>Does it require running <code>npm install</code> inside the skill folder?</strong></summary>

<br>

> No for core workflows. Both the headless 4K Chromium renderer (`engine/`) and the 60 FPS Workbench UI (`scripts/ui/`) use zero third-party packages — only Python (`opencv-python`, `numpy`), Node.js `24+`, Chrome/Edge, and FFmpeg/FFprobe. External frameworks like Remotion or GSAP are installed only inside separate user project directories when you specifically pick those engines.

</details>

<details><summary><strong>How do I mark and delete revision feedback cleanly?</strong></summary>

<br>

> Click a point or drag a box on the stage viewport, press `[ In` / `Out ]` (or `I` / `O` keys, or `Shift+Drag` on the timeline track) to attach a frame clip range, and click **Save Note**. Right-clicking any draft selection, saved pin/box, badge, or timeline range bar deletes it immediately, and **Copy AI Prompt** exports all open notes cleanly for your coding agent.

</details>

<details><summary><strong>How do I run the full automated test suite?</strong></summary>

<br>

```bash
python -B -m pytest -p no:cacheprovider tests/ -v
```

</details>

---

## Credits

kinearc's code, its WebGL runtime (`assets/craft/kinearc-gl3d.js`), the demo renders and the SFX pack (synthesised by `scripts/build_sfx_pack.py`) are original and MIT-licensed. kinearc bundles no third-party code, models, fonts or samples. It drives these tools, which you install yourself under their own licenses:

* [FFmpeg](https://ffmpeg.org) (LGPL/GPL) and [Google Chrome / Chromium](https://www.chromium.org) through the DevTools Protocol and WebCodecs (Chromium: BSD)
* [OpenCV](https://opencv.org) (Apache-2.0) and [NumPy](https://numpy.org) (BSD-3)
* Optional pipelines: [Remotion](https://www.remotion.dev) (Remotion License: free for individuals and small teams, companies above a small size need a paid company license, see [remotion.dev/license](https://www.remotion.dev/license)), [Motion Canvas](https://motioncanvas.io) (MIT), [Manim Community](https://www.manim.community) (MIT), [Blender](https://www.blender.org) (GPL)
* AI music and foley: [local-ai-forge](https://github.com/jogurii/local-ai-forge) (MIT). Its models have their own licences, listed in its README
* Fonts are referenced by name only (Inter: SIL Open Font License; system UI fonts). Install them yourself.

Techniques: Savitzky-Golay smoothing (Savitzky & Golay, 1964) and Karplus-Strong string synthesis (Karplus & Strong, 1983).

## License

Released under the [MIT License](LICENSE). Any fonts, footage, music, or brand assets you supply to your own projects remain subject to their respective licenses.
