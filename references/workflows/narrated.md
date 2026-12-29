# Workflow: Narrated Explainer

The voice sets the timing. Use it for explainers, tutorials, data stories, news and narrated shorts, vertical or wide.

**Styles:** `editorial-ui-data`, `illustrated-explainer`, `3d-breakdown-and-map`, `brick-diorama-3d`, `pixel-retro-animated`.

```bash
python scripts/kinearc_cli.py manifest init my-video --workflow narrated --style editorial-ui-data --title "My video"
```

Then follow `kinearc next <folder>`. It prints the sections below one at a time and records what the owner approved.

## Gate 1: script and storyboard
1. Write `BRIEF.md`, `STYLE.md` and the script. Read the script aloud once and cut what you stumble over.
2. Fill the 12-field shot sheet in `STORYBOARD.md` (`references/director-shot-sheet.md`). Pick a pacing mode: `human-explainer`, `fast-shorts` or `cinematic`.
3. Confirm script and storyboard with the owner.

## Gate 2: style frames
If the owner wants to edit the layers by hand, choose ArtCraft now: `references/artcraft.md`.

Two or three finished stills on a board. Steps are in `references/build-and-check.md`, section 1.

## Gate 3: voice, then music and effects
1. **Voice first, at `-14 LUFS`.** Best source is a recording by the owner. Otherwise use a voice profile kept outside Git in `~/.kinearc/voices/` (`kinearc voice profile save|add-mood`, then `profile:<name>:<mood>`; the optional `voxcpm` engine clones Indonesian and English through `local-ai-forge`; keep reference clips 5-8 s, raw, without noise removal, and save their exact words with `--ref-text`), Gemini TTS (`--engine gemini`) or Edge TTS (`rate: "-1%"`, `beat_gap: 0.34-0.40s`). Approve the voice before setting scene lengths.
2. **Compile the timing.** `kinearc storyboard compile` writes `words.json`, `captions.json`, `timeline.json` and `voice_envelope.json`. Captions on screen come from the script, never from speech recognition: `kinearc captions --script script.txt --asr words.json --out captions_clean.json`.
3. **Music.** Follow the Audio Ladder (`references/sourcing.md`): 2-3 instruments with clear roles (`kinearc bgm ai`, VST3 / `kinearc song`, or a track with a clear licence). Cut loops on bar lines with `kinearc media sfx-loop raw.wav loop.wav --bpm <B> --bars <N> --preview`. Room ambience stays near `-30 dB` (`0.04-0.05`).
4. **Effects.** Build and place them with `references/sound-effects.md`. Then set the levels against music and voice:

```bash
python scripts/kinearc_cli.py sfx-balance --song bgm.wav --song_vol 0.35 --voice vo.wav --cues out/sfx/cues.json --out_dir out/mix --level soft
```

Use `out/mix/cues_balanced.json` in the final mix with `sfx_vol: 1.0` and the same `bgm_vol`. When setting levels by hand instead: `sfx_duck: true`, `sfx_vol: 0.65-0.75`, single cues `0.16-0.26`.
5. Leave a `1.5-1.8 s` tail and use `--fade_out`. Let the owner listen to the takes on a page (`kinearc media sfx-audition`, `kinearc sfx board`).

## Build and Gate 4
Build, preview, render and check with `references/build-and-check.md`. The checks for this workflow:

```bash
python scripts/kinearc_cli.py check out/final.mp4 --manifest my-video/design-manifest.json --timeline timeline.json --script script.txt --lang en --cues out/mix/cues_balanced.json
```

For voice engines, dubbing, covers and publishing see `references/shorts-pipeline.md`.
