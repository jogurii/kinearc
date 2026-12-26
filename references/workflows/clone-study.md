# Workflow: Clone for Study

A reference video sets everything. Use it to learn how a piece is made, to test whether your tools reach that level, or to rebuild a video the owner has the rights to.

There is no style to choose: the reference is the style.

```bash
python scripts/kinearc_cli.py manifest init my-study --workflow clone-study --title "Study"
```

Then follow `kinearc next <folder>`. It prints the sections below one at a time and records what the owner approved.

A clone of someone else's work stays private, including its audio. What may be taken into new work is listed in `references/reference-to-original.md`, section 1.

## Gate 1: scope
Agree on the length, and on whether the sound is rebuilt too. Clone the whole piece once, transitions included.

## Measure and rebuild
1. Follow the stages in `references/video-cloning.md`: `extract`, `track`, `measure`, `extract-audio`, then `verify`.
2. **Gate 2:** three rebuilt frames beside the original.
3. **Gate 3, only if the sound is rebuilt:** `references/song-from-reference.md`. Use the blind listening page (`kinearc ear abx`); numbers alone passed takes that listeners could tell apart.

## Find the small faults
```bash
python scripts/kinearc_cli.py micro-audit reference.mp4 clone.mp4
python scripts/kinearc_cli.py micro-audit reference.mp4 clone.mp4 --loupe 113,114,115 --box 600,500,860,815
```

Fix the worst findings, render, run it again. When the owner sees a fault the tool missed, add a check for that kind of fault before fixing it.

## Gate 4
```bash
python scripts/kinearc_cli.py check clone.mp4 --manifest my-study/design-manifest.json --reference reference.mp4
```

`clone` rarely reaches zero because compression noise counts too. Look at the picture it writes and decide which findings a viewer could notice.

To turn the study into your own piece, continue with `references/reference-to-original.md` and `references/workflows/music-led.md`.
