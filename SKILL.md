---
name: kinearc
description: Use when a video should be made, edited, checked or cloned with code. Covers narrated explainers and shorts, talking-head and hybrid edits, music-led motion graphics (logo films, showreels, teasers, channel intros), and 1:1 study clones of a reference video or its sound. Also for single steps such as word-timed captions, voice-over, original music, sound effects from real recordings, audio mixing, color grading, beat-sync checks, before/after comparison of two renders, covers and 4K 60fps rendering from HTML, SVG, Canvas or Three.js scenes.
---

# `kinearc`: video from code

Videos made with HTML, SVG, Canvas, Three.js, Blender and real footage. `kinearc <command>` means `python scripts/kinearc_cli.py <command>`.

## Making a whole video

`kinearc next` holds the order of work. It shows one step, prints the part of the guide that belongs to it, and says how to record the result.

1. `kinearc doctor --strict`, once per machine.
2. Choose the workflow by what sets the timing. If two fit, the voice wins over the music.

| What sets the timing | Workflow | Guide |
| :--- | :--- | :--- |
| A voice-over or script | `narrated` | `references/workflows/narrated.md` |
| A recording of a person | `footage` | `references/workflows/footage.md` |
| A song, no narration | `music-led` | `references/workflows/music-led.md` |
| A reference video to rebuild | `clone-study` | `references/workflows/clone-study.md` |

3. `kinearc manifest init <folder> --workflow <name> --title "..."`
4. `kinearc next <folder>`. Do that step, show the owner what it asks for, record the answer with the command it prints, and repeat until every step is done.

Rules:
- Run `kinearc next` before every step, also when an older project has a recipe ready to copy.
- `--pick` and `--why` hold the owner's own words. Never fill them in yourself. If the owner says "you choose", record exactly that.
- `kinearc render` refuses a full render until the steps before the film are approved. `--draft` gives a half-size draft. In the music-led workflow each full render also waits for the owner's answer to the last one: `--done film --pick`, `--reject "<their words>"` (back to the rough version) or `--fix "<their words>"` (small change). `--no-workflow "reason"` is for tests and examples; tell the owner when you use it.
- A small fix to an approved video needs no new approval: render the change and compare with `kinearc check new.mp4 --previous approved.mp4 --expect <seconds>`.
- An AI cannot hear. Sound is judged by the owner.

## One step only
Captions, a mix, effects, a grade, a cover: skip the workflow and open the guide for that step in `references/index.md`, which also lists the commands by job.

## Looks
A look is how the video appears; the workflow is how it is made. These are ready to use, and an own look is fine too (`references/soft-3d.md` and `references/flowing-transitions.md` have two more).

| Look | For | Workflows |
| :--- | :--- | :--- |
| `references/styles/editorial-ui-data.md` | Interfaces, charts, data stories | narrated, music-led |
| `references/styles/illustrated-explainer.md` | PNG/SVG illustration, lip-synced cutout puppet | narrated, music-led |
| `references/styles/3d-breakdown-and-map.md` | Real `.glb` teardowns, route maps | narrated, music-led |
| `references/styles/brick-diorama-3d.md` | Brick and toy-diorama sets | narrated, music-led |
| `references/styles/pixel-retro-animated.md` | Animated pixel art, `sprite-stacking` props | narrated, music-led |
| `references/styles/clipper-talking-head.md` | Speaker with clean captions (`kinearc face`) | footage |
| `references/styles/hybrid-face-coded.md` | Speaker with coded inserts (`kinearc face --mode hybrid`) | footage |

## Code or ArtCraft
Scenes in code are the default. When the owner wants to edit layers by hand or needs separate asset files, and the ArtCraft apps are installed (`kinearc doctor`), finish the piece there: `references/artcraft.md`. Offer it once per project, before Gate 2, and record a yes with `kinearc next <folder> --use artcraft`.

## Always
- Every scene draws from `window.kinearc.seek(t)` alone, never from the clock.
- Author at 1080x1920 or 1920x1080 and render 4K with `--scale 2`.
- Where pictures and sound come from, best source first: `references/sourcing.md`.
- Other skills to hand work to: `references/index.md`.
