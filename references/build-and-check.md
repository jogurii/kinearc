# Build, Render and Check (All Workflows)

The workflow guide decides the order. This guide holds the steps every workflow shares.

## 1. Assets and style frames (Gate 2)
- Prepare real assets first, following the sourcing ladder in `references/sourcing.md`: `kinearc media cutout`, `kinearc face prepare`, `kinearc asset3d`, or Blender `--eevee`.
- With the optional `local-ai-forge` skill, note every AI voice, sound, picture, 3D model or clip in `ai-assets.json` while planning and make them together (`references/asset-list.md` in that skill). Narration goes first.
- Turn black-background AI VFX clips into straight-alpha flipbook overlays with `kinearc vfx-flipbook flipbook|grade|audit` (checks transparent cell borders so overlays never show hard quad edges).
- Render 2-3 stills and look at them: `python scripts/kinearc_cli.py stills --scene kinearc.project.json --times 2.0 --out_dir out/styleframes`.
- When the look is open, render the same frames with 2-3 grades from `assets/looks/`, or a `grade match` against the reference, and let the owner choose the grade separately (`references/grading.md`).
- Show them on a board (`kinearc board build spec.json --out out/gate2-board.html`) and lock the picks with `kinearc manifest lock`.

## 2. Scenes
- Write deterministic `window.kinearc.seek(t)` scenes. Helpers in `assets/craft/`: `kinearc-flow.js` and `kinearc-dots.js` (shot changes without cuts, `references/flowing-transitions.md`), `kinearc-soft3d.js` (rubber 3D objects that melt into each other, `references/soft-3d.md`), `kinearc-morph.js` (one hero turning into something else on a beat, `references/hero-morphs.md`), `kinearc-stage-dom.js` (HTML, CSS and SVG typography), `kinearc-camera.js` (Three.js shot presets, guards against floor, shadow and z-fighting flicker), `kinearc-puppet.js` (four-state lip sync from the voice envelope, blinks, emotion beats, sprites chosen by speed), `kinearc-explainer2d.js`, `kinearc-gl3d.js`, `kinearc-glb3d.js`.
- Keep master scenes at the project root with `./` asset paths, so `stills` and `render` use the same HTTP root.
- `await Promise.all([document.fonts.load(...)])` before `document.fonts.ready`, or Canvas text falls back to a system serif.
- Scenes in `<script type="module">` with top-level `await` declare `window.ready = new Promise(...)` in a plain `<script>` first (`references/kinearc-engine.md`).
- Align character sheets with `kinearc sprite-prep`. Index reusable brand assets with `kinearc catalog scan`.
- Vertical copy stays inside `x: [72..930]`, `y: [220..1560]`, with `editorial-clean` captions and no pill boxes.
- Effects can be written next to the movement as `@cue` directives and collected with `kinearc autocue`.

## 3. Preview before the slow render
1. Mix the sound alone, about 3 seconds of work: `python scripts/kinearc_cli.py audio mix --voice vo.wav --bgm bgm.wav --sfx cues.json --duration <T> --loudnorm --out preview_audio.mp3`.
2. Build the player and serve it over `http`: `python scripts/kinearc_cli.py preview --scene scene.html --duration <T> --audio preview_audio.mp3 --shots shots.json --out preview_live.html`. Check motion, staging, sync and the 360 px phone view.
3. Render one still per scene and 4-6 frames across every cut or whip. Look at each frame for overlap, contrast, blur and platform buttons.
4. Narrated pieces: `python scripts/kinearc_cli.py audit --timeline timeline.json --profile human-explainer` (or `fast-shorts`, `cinematic`). Shots of one scene share a `scene_id`; the limits are in `references/director-shot-sheet.md`.

## 4. Grade and render
- Three.js scenes grade in the browser through `assets/craft/kinearc-grade.js`. DOM scenes, footage and Blender plates grade after render: `python scripts/kinearc_cli.py grade apply <look.json> in.mp4 out.mp4`. Both read the same `.cube`.
- `python scripts/kinearc_cli.py render --project kinearc.project.json --out out/final.mp4 [--scale 2] --json-progress`. It waits until the earlier steps of `kinearc next` are approved; use `--draft` before that. With narration the mix adds `--voice-polish --sfx-duck --loudnorm`.

## 5. Final check (Gate 4)
`kinearc check` runs the checks of the project's workflow and lists the ones it could not run. The workflow guide has the full command.

| Check | Input | Fails when |
| :--- | :--- | :--- |
| `file` | the video | size or frame rate differs from the manifest, loudness is more than 1.5 LU from the target, true peak is above -1 dB, sound is missing |
| `pacing` | `--timeline` | the timeline breaks the pacing limits |
| `speech` | `--script` | scripted words cannot be heard in the mix |
| `effects` | `--cues` | a take repeats, a file is silent, clipped or cut off, too many effects pile up, or the music covers an effect (needs `cues_balanced.json` from `sfx-balance`) |
| `song` | `--song-sources` | nobody wrote down what the song is made of, a one-shot is missing or is really a loop, or the main way of `references/song-from-reference.md` was skipped without a reason |
| `storyboard` | `--shots` | the plan repeats a framing or keeps one job for the hero, the hero is too thin, two neighbouring shots look the same on screen, shots are shorter than 1.4 s on average, or there is more than one hard cut per ten seconds |
| `beats` | `--hits` | the picture ignores strong hits; with `--loop`, the seam jumps |
| `song_overlap` | `--notes` | the notes are too close to the reference song |
| `clone` | `--reference` | small differences are left |

**After every revision**, in any workflow, compare with the version the owner approved:

```bash
python scripts/kinearc_cli.py check new.mp4 --manifest design-manifest.json --previous approved.mp4 --expect 12-14.5
```

It fails when anything outside those seconds changed. Compression noise can show up here; open `.kinearc_analysis/changes/micro_audit.png` before deciding.

A passed check is not a review. Look at the frames, let the owner listen, and put the results with everything under `not_checked` on the final board (`kinearc board build` with `before_img` and `after_img`). For VFX shots, you can also score the rendered filmstrip independently with the `vfx-review` skill's 9-criterion rubric (`read`, `timing`, `layering`, `shape_change`, `motion`, `placement`, `tail`, `identity`, `coherence`).

## 6. Hand over
- Cover and post text: `kinearc cover`, `kinearc publish`.
- Captions to edit in After Effects: give `words.json` to the `captions` skill for `captions_green.mp4` or `captions_alpha.mov`.
