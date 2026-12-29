<p align="center">
  <img src="assets/promo-demo.webp" width="100%" alt="kinearc showreel: animated titles, a chart, a 3D desk scene and a wordmark" />
</p>

# kinearc

kinearc is a skill for AI coding agents that makes videos from code. The agent writes scenes in HTML, SVG, Canvas or Three.js. kinearc renders them with Chrome and FFmpeg, up to 4K at 60 fps, and helps with the voice, music, sound effects and final checks.

You choose the concept, the look and the sound. A full render waits until those choices are recorded.

[![MIT License](https://img.shields.io/badge/license-MIT-3ad29f?style=flat-square)](LICENSE)
[![CI](https://github.com/jogurii/kinearc/actions/workflows/ci.yml/badge.svg)](.github/workflows/ci.yml)

## Install

You need Python 3.9 or newer, Node.js 24 or newer, Chrome, Edge or Chromium, and FFmpeg with FFprobe on your `PATH`.

```bash
git clone https://github.com/jogurii/kinearc.git
cd kinearc
pip install -r requirements.txt
python install.py --agent all
python scripts/kinearc_cli.py doctor --strict
```

`doctor` lists anything that is missing. To install for one agent only:

| Target AI Coding Agent | Command | Destination Path |
| :--- | :--- | :--- |
| **Antigravity** (App & CLI) | `python install.py --agent gemini` | `~/.gemini/config/skills/kinearc` |
| **Kiro** | `python install.py --agent kiro` | `~/.kiro/skills/kinearc` |
| **Claude Code** | `python install.py --agent claude` | `~/.claude/skills/kinearc` |
| **Codex / OpenCode / Gemini CLI / Windsurf / Copilot** | `python install.py --agent agents` | `~/.agents/skills/kinearc` |
| **All Global Agent Folders** | `python install.py --agent all` | All 4 global roots above |
| **Live Development Link** (edits sync immediately) | `python install.py --agent all --link` | Symlinks / Windows junctions |
| **Custom Directory** | `python install.py --skill-dir /path/to/skills` | `<path>/kinearc` |

## Make a video

Ask your agent for a video and name the skill, for example: "Use kinearc to make a 10 second clip that follows this song." The agent then works through these commands:

```bash
python scripts/kinearc_cli.py manifest init my-piece --workflow music-led --title "My piece"
python scripts/kinearc_cli.py next my-piece
```

`next` shows one step with its instructions and records your answer before it moves on. The steps depend on what sets the timing:

| Workflow | Timing comes from | Use it for |
| :--- | :--- | :--- |
| [narrated](references/workflows/narrated.md) | a voice | explainers, tutorials, news |
| [footage](references/workflows/footage.md) | a recording of a person | talking-head clips with captions and inserts |
| [music-led](references/workflows/music-led.md) | a song | logo films, teasers, motion pieces |
| [clone-study](references/workflows/clone-study.md) | a reference video | learning how a piece was made |

Until you have approved the earlier steps, `render` only makes half-size drafts with `--draft`.

## Edit the result by hand

By default you get a finished video and the code behind it. If you also want to open the piece and move things yourself, tell your agent to finish it in [ArtCraft](https://github.com/storytold), a family of free desktop apps:

| App | What you edit there |
| :--- | :--- |
| VectorCraft, PhotoCraft, FigCraft | drawings, photos, interface layouts |
| EffectCraft | animated layers and effects |
| FilmCraft | the cut, transitions and subtitles |
| SoundCraft | music, voice and effects on separate tracks |

Every asset stays in its own file, next to a list of where it came from. ArtCraft is optional, and `doctor` shows which apps it found. [references/artcraft.md](references/artcraft.md) has the details.

## Try an example

```bash
python scripts/kinearc_cli.py render --project examples/hero-morphs/kinearc.project.json --out out/hero_morphs.mp4 --no-workflow "example"
python scripts/kinearc_cli.py ui --project examples/kinearc-tutorial/kinearc.project.json
```

The first command renders a 10 second vertical clip without sound. The second opens the workbench (`scripts/kinearc_ui.py`), where you can play a scene, compare it with a reference frame by frame, leave notes for the agent and export. [examples/README.md](examples/README.md) lists all the examples.

## How it works

A scene draws itself for any given time through `window.kinearc.seek(t)`. [engine/render.mjs](engine/render.mjs) opens it in headless Chrome, asks for each frame in turn and passes the pictures to FFmpeg, so a slow computer never drops frames. The Python commands handle timing, sound and checks.

The checks cover measurable faults, such as motion that ignores the beat, hard cuts, effects hidden by the music and wrong loudness. They can't tell you whether a video is good. You still have to watch it and listen.

Voice cloning, local AI models, ArtCraft, Blender, Remotion, Motion Canvas and Manim are optional.

## Documentation

- [SKILL.md](SKILL.md) is what the agent reads first
- [references/index.md](references/index.md) lists every guide by step
- [references/kinearc-engine.md](references/kinearc-engine.md) covers the project file and the renderer
- [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), [CHANGELOG.md](CHANGELOG.md) and [ROADMAP.md](ROADMAP.md)

Run the tests with `python -m pytest tests/`.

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
