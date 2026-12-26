# Examples

Run every command from the repository folder. `--no-workflow` is needed because the examples are finished pieces without approval steps.

## 1. Showreel (`kinearc-promo-3d/`)
28 seconds at 60 fps, wide (1920x1080) or vertical (1080x1920).

```bash
python scripts/kinearc_cli.py ui --project examples/kinearc-promo-3d/kinearc.project.json
python scripts/kinearc_cli.py render --project examples/kinearc-promo-3d/kinearc.project.json --out out/promo.mp4 --no-workflow "example"
python scripts/kinearc_cli.py render --project examples/kinearc-promo-3d/kinearc.vertical.project.json --out out/promo_vertical.mp4 --no-workflow "example"
```

Add `--scale 2` for 4K.

## 2. Walkthrough (`kinearc-tutorial/`)
18 seconds, 1920x1080 at 60 fps. Four steps from setup to export.

```bash
python scripts/kinearc_cli.py render --project examples/kinearc-tutorial/kinearc.project.json --out out/tutorial.mp4 --no-workflow "example"
```

## 3. One Ball, Seven Jobs (`hero-morphs/`)
A 10 s vertical clip that chains the five transformations of `references/hero-morphs.md`. A ball completes the word "pagi" (morning), becomes the sun, an egg yolk, a traffic light, a mouth and the front of a bus, then fills the screen for "lagi" (again).

```bash
python scripts/kinearc_cli.py shots examples/hero-morphs/shot_plan.json
python scripts/kinearc_cli.py song build examples/hero-morphs/score.json --out_dir out/song
python scripts/kinearc_cli.py render --project examples/hero-morphs/kinearc.project.json --out out/silent.mp4 --no-workflow "example"
ffmpeg -i out/silent.mp4 -i out/song/song.wav -c:v copy -c:a aac -b:a 256k out/hero_morphs.mp4
```

## 4. Narrated short (`shorts-showcase-abc/`)
A 16.5 second storyboard with captions, sound cues and timeline files, for studying the `narrated` workflow.
