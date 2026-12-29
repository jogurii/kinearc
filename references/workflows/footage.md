# Workflow: Speaker Footage

A real recording sets the timing. Use it for talking-head clips, podcast cuts, commentary, and footage with coded inserts.

**Styles:** `clipper-talking-head` (the speaker carries it) or `hybrid-face-coded` (speaker plus coded scenes).

```bash
python scripts/kinearc_cli.py manifest init my-clip --workflow footage --style clipper-talking-head --title "My clip"
```

Then follow `kinearc next <folder>`. It prints the sections below one at a time and records what the owner approved.

## Gate 1: what stays in
1. Watch the whole recording. Choose the part that makes sense without the rest, and write the hook in the speaker's own words.
2. Prepare it: `kinearc face prepare --video raw.mp4 --out-dir proj --min-silence 0.72`. This crops to the target shape and removes long pauses while keeping breaths. Do not chop natural speech into jump cuts.
3. List the inserts with their times: what the viewer sees and which sentence it supports. Confirm the cut and the list with the owner.

## Gate 2: style frames
If the owner wants to edit the layers by hand, choose ArtCraft now: `references/artcraft.md`.

Three stills: hook headline over the face, a caption in the middle of a sentence, and one insert. Check that nothing covers the eyes or mouth. Inserts share the palette and font locked in the manifest.

## Gate 3: sound
1. The speaker's voice is the hero: `voice_polish: true`, `-14 LUFS`.
2. Captions come from a corrected transcript: `kinearc captions --script script.txt --asr words.json --out captions_clean.json`.
3. Music is a quiet bed (`bgm_vol: 0.12-0.15`, ducked). Effects only when an insert enters or moves (`references/sound-effects.md`), set with `kinearc sfx-balance --song bgm.wav --song_vol 0.15 --voice voice.wav --cues out/sfx/cues.json --out_dir out/mix --level soft`.

## Build and Gate 4
Mixing screen recordings, picture in picture and pause cutting are in `references/audio-and-footage.md`. Render and check with `references/build-and-check.md`. The checks for this workflow:

```bash
python scripts/kinearc_cli.py check out/final.mp4 --manifest my-clip/design-manifest.json --script script.txt --lang en --cues out/mix/cues_balanced.json
```

Look yourself at whether captions or inserts cover the face; no command checks that.
