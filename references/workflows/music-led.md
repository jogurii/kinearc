# Workflow: Music-Led Motion Piece

The song sets the timing and there is no narration. Use it for logo films, showreels, product teasers, channel intros and motion pieces.

**Styles:** any look from `editorial-ui-data`, `illustrated-explainer`, `3d-breakdown-and-map`, `brick-diorama-3d`, `pixel-retro-animated`. Take the look from the style file and ignore its narration and pacing notes.

```bash
python scripts/kinearc_cli.py manifest init my-piece --workflow music-led --style pixel-retro-animated --title "My piece"
```

## Gate 1: concept
1. Choose the story pattern. The one tested here is **one hero object that links every shot**: it changes size and job, and it leaves each shot where it enters the next.
2. Write the storyboard as a table: seconds, what the hero does, what causes the change of world, which sound it lands on. Concept rules: `references/reference-to-original.md`, section 3.
3. Name the weakest scene and replace it before showing the storyboard.
4. Working from someone else's piece? Run `references/workflows/clone-study.md` first, privately.

## Gate 2: three finished stills
They settle palette, scale and lettering. Steps are in `references/build-and-check.md`, section 1.

## Gate 3: the song, before any animation
1. Make it with the **Audio Ladder** (`references/song-from-reference.md`): render custom DAW-grade stems via VST3 (`Surge XT` + `pedalboard`) and audited dry one-shots with exact `hits.json` (section 3b), use pure-code `kinearc song` as CPU fallback, use `kinearc bgm ai`, or map a licensed track with `kinearc ear map song.wav`.
2. The owner approves the song by ear. Build on the exact take they picked.
3. When a reference song was studied, compare the notes: `kinearc ear overlap`.

## Build
1. Every movement reads the same `hits.json`. The contact frame lands on the sound, so the jump starts earlier. Give weak hits a small visible answer, let the surroundings move with the music, and freeze or dim in silence.
2. Animate in stretches of 7 to 9 seconds and show each one.
3. For motion blur, render extra frames and average them (`references/kinearc-engine.md`).
4. For a loop, begin and end at rest in the same pose.
5. Effects come last. Write one event per visible contact, build them with `references/sound-effects.md`, then:

```bash
python scripts/kinearc_cli.py sfx-balance --song song.wav --cues out/sfx/cues.json --out_dir out/mix --level medium
```

## Gate 4
Render with `references/build-and-check.md`. The checks for this workflow:

```bash
python scripts/kinearc_cli.py check out/final.mp4 --manifest my-piece/design-manifest.json --hits out/song/hits.json --cues out/mix/cues_balanced.json --notes mine.json reference.json --loop
```

Leave out `--loop` for a piece that ends, and `--notes` when no reference song was studied.
