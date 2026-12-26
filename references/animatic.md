# Rough moving versions of several concepts

A concept that reads well can still be dull on screen. Before Gate 2, turn three concepts into animatics with the same song, let the owner watch them side by side, and drop the weak ones.

```bash
python scripts/kinearc_cli.py animatic a.json b.json c.json --song song.wav --out_dir out/animatic
```

It writes one video and one sheet per concept and `compare.html`. Open that page in a normal browser; previews inside an editor may block local video. The command fails when a storyboard has the faults `kinearc shots` looks for, when the claimed `hero_size` does not match the sketch, or when two concepts give the hero mostly the same jobs.

## Making the three concepts
- Change what the hero is or what drives the piece. A new place or order for the same idea is not a new concept. Useful starting points: the object itself takes other jobs, the empty space it leaves becomes the hero, one shape turns out to belong to a different thing in every shot.
- Use the owner's approved song, or a click track with the main hits.
- Everything stays grey except the hero. If a shot only works once it has colour and texture, the shot is weak.
- Look at the sheet with the labels covered. A shot nobody can name needs another picture.

## Format
Each file is a `shot_plan.json` with `title`, `idea` and a `sketch` in every shot:

```json
{"title": "The gap", "idea": "The hero is the light where a bar is missing.", "shots": [
  {"start": 2, "end": 3, "hero_as": "an open door", "action": "swings wide on the clap", "place": "dark room", "framing": "medium", "hero_size": 0.5, "cause": "the gap is pushed open",
   "sketch": {
     "ground": 0.1,
     "hero": {"shape": "box", "keys": [{"t": 2, "x": 0.5, "y": 0.44, "w": 0.17, "h": 1.0}, {"t": 2.25, "w": 0.5, "ease": "snap"}]},
     "world": [{"shape": "round", "x": 0.5, "y": 0.4, "w": 0.15, "h": 0.15, "tone": 0.05, "at": 2.5, "in": "rise", "front": true}],
     "camera": [{"t": 2, "zoom": 3}, {"t": 2.5, "zoom": 1}]}}]}
```

- `x`, `y`: centre, as a share of the frame. `w`, `h`: share of the short side. `turn`: degrees. `ground` and `tone`: 0 black to 1 white.
- `shape`: `box` (with `soft` 0 to 0.5 for round corners), `round`, `wedge`, or `text` with `h` as its height.
- `keys`: each key is reached at its `t` in song time. What it leaves out stays as it was. `ease`: `smooth`, `fall`, `snap`, `pull`, `steady`. `time` limits how long the move takes; without it the move starts at the previous key.
- World shapes also take `at` and `until`, `in` (`rise`, `drop`, `grow`), `front` to cover the hero, and `repeat` (`n`, `dx`, `dy`).
- `camera`: `zoom`, and the point `x`, `y` it looks at.
