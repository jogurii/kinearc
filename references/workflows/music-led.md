# Workflow: Music-Led Motion Piece

The song sets the timing and there is no narration. Use it for logo films, showreels, product teasers, channel intros and motion pieces.

**Styles:** any look from `editorial-ui-data`, `illustrated-explainer`, `3d-breakdown-and-map`, `brick-diorama-3d`, `pixel-retro-animated`. Take the look from the style file and ignore its narration and pacing notes.

```bash
python scripts/kinearc_cli.py manifest init my-piece --workflow music-led --title "My piece"
```

Then follow `kinearc next <folder>`. It prints the sections below one at a time and records what the owner approved.

## Keep the number of rounds low
Most rejected rounds come from work that was made before the owner had chosen its direction. Ask or show first, in this order, and finish one before starting the next:

1. **Concept:** three animatics, one pick.
2. **Look:** three finished stills in different looks, one pick.
3. **Song style:** one question, before making any song: "Which song or clip should it feel like?" A named song, a genre or "you choose" are all answers.
4. **Song:** one take in that style, heard over the animatic. If it is refused, ask what is wrong (notes, sounds or rhythm) before making another. Do not answer with three new guesses.
5. **Rough version:** the whole piece moving, in plain shapes, as a draft. The owner approves the movement here.
6. **Film:** the approved movement finished, with every shot growing out of the one before.

**When the owner refuses the film**, do not answer with another full render. Record it with `kinearc next <folder> --reject "<their words>"`, which goes back to the rough version, or further with `--back-to concept` when the idea itself is wrong. Say what the fault is, change `shot_plan.json`, and show the new idea before building. `--fix "<their words>"` is only for a small change to a film they otherwise like. When the owner names a reference, study it before the next version, and take its principles without its scenes.

Read the guide of a step before starting it, also when an older project has a recipe ready to copy. Check your own stills through every change and fix what you find before showing the film.

## Gate 1: concept
1. Choose the story pattern. The one tested here is **one hero object that links every shot**: it changes size and job, and it leaves each shot where it enters the next. Ready transformations and when to use them: `references/hero-morphs.md`.
2. Write the storyboard as `shot_plan.json`, one entry per shot: `start`, `end`, `hero_as` (what the hero is in this shot), `action`, `place`, `framing`, `hero_size` (thinner side divided by the short side of the frame) and `cause` (what turns the last shot into this one). Name the sound it lands on in `action`. Concept rules: `references/reference-to-original.md`, section 3.
3. Run `python scripts/kinearc_cli.py shots shot_plan.json` and change the plan until it passes. It rejects a hero that keeps one job, neighbouring shots with the same framing and job, a hero under 3% of the frame, and one size throughout. Change the idea, not the wording: the pictures are compared later.
4. Name the weakest scene and replace it before showing the storyboard.
5. When the concept is still open, do steps 1 to 4 for three different ideas and show them as animatics: `references/animatic.md`. The owner picks from moving pictures, not from text. They need a song or a click track, so settle a rough one first.
6. Working from someone else's piece? Run `references/workflows/clone-study.md` first, privately.

## Gate 2: three finished stills
If the owner wants to edit the layers by hand, choose ArtCraft now: `references/artcraft.md`.

They settle palette, scale and lettering. Do not animate before the owner has picked a look, even when the concept is already approved. Steps are in `references/build-and-check.md`, section 1.

## Gate 3: the song, before any animation
1. Ask for the style first (see "Keep the number of rounds low"). With "you choose", offer genres that differ clearly, not variants of one. Then make it with the **Audio Ladder** (`references/song-from-reference.md`): render custom DAW-grade stems via VST3 (`Surge XT` + `pedalboard`) and audited dry one-shots from a local AI model with exact `hits.json`. Section 3b lists what to use when the machine cannot run the model, down to pure-code `kinearc song`. Otherwise use `kinearc bgm ai`, or map a licensed track with `kinearc ear map song.wav`.
2. Write `song_sources.json`, which says what every part is made of, and run `python scripts/kinearc_cli.py song-check song_sources.json`. It fails when the main way of section 3b was skipped without a written reason. Do this before the owner listens, and tell them when the song was made another way.
3. The owner approves the song by ear. Build on the exact take they picked.
4. When a reference song was studied, compare the notes: `kinearc ear overlap`.

## Build
1. Every movement reads the same `hits.json`. The contact frame lands on the sound, so the jump starts earlier. Give weak hits a small visible answer, let the surroundings move with the music, and freeze or dim in silence.
2. Block the whole piece first with plain shapes (the chosen animatic is a start), render it small and run `python scripts/kinearc_cli.py shots shot_plan.json --video animatic.mp4`. It fails when two neighbouring shots look the same, whatever the plan calls them. Look at `shots.png` too: weak shots show when they stand side by side. A pass only means the known faults are absent: it does not compare the picture with the words of the plan, so do that yourself, shot by shot. Show the owner the draft and record `--done rough`. Do not finish the look before that.
3. Write the hero's poses for the whole piece as one list and move between shots with `references/flowing-transitions.md`, without hard cuts. For a rubber or toy look, `references/soft-3d.md` has the renderer. A piece up to about 10 seconds is shown whole; a longer one in stretches of 7 to 9 seconds.
   Draw the piece as one world with one time line. A function per shot with its own background and its own hero position gives a slide show, even when circles open between the slides.
   Movement is spent on the changes and the big hits, and a picture that has landed rests. Constant drift or wobble does not cure a piece that feels still; a change of place, distance or shape does. `frozen_count` in `beat-sync` is information, not a score to bring to zero.
   Numbers and claims on screen are real or left out.
4. For motion blur, render extra frames and average them (`references/kinearc-engine.md`).
5. For a loop, begin and end at rest in the same pose.
6. Effects come last. Skip contacts the song already plays, because an effect on the same note at the same time is covered. Write one event per remaining visible contact, build them with `references/sound-effects.md`, then:

```bash
python scripts/kinearc_cli.py sfx-balance --song song.wav --cues out/sfx/cues.json --out_dir out/mix --level medium
```

## Gate 4
Render with `references/build-and-check.md`. The checks for this workflow:

```bash
python scripts/kinearc_cli.py check out/final.mp4 --manifest my-piece/design-manifest.json --shots my-piece/shot_plan.json --hits out/song/hits.json --song-sources out/song/song_sources.json --cues out/mix/cues_balanced.json --notes mine.json reference.json --loop
```

Leave out `--loop` for a piece that ends, and `--notes` when no reference song was studied.
