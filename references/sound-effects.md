# Sound Effects That Do Not Sound Synthetic

Used by every workflow. Effects sound cheap mostly for three reasons: they are made of pure tones, the identical file plays again and again, and each one seems to sit in a different room. The steps below deal with each.

## 1. Choose a source
1. **Recordings** first: a folder of licensed or CC0 sounds, or your own phone recordings of paper, wood, cloth, keys and water. Read the licence of the library.
2. **AI foley** through the optional `local-ai-forge` skill (`kinearc sfx batch`), dry and short. Avoid AI laughs, sighs and shrill chimes.
3. **Synthesis** (`kinearc sfx-pack`) for retro games, small interface clicks, or a machine with nothing else. Say so in the report.

## 2. Describe each sound as layers
`sounds.json` gives every project its own set. A contact usually needs an attack (the first click) and a body (the weight). Add a tail only for big moments.

```json
{
  "land": {"kind": "hit", "takes": 6, "layers": [
    {"role": "body", "find": ["books falling", "box drop"], "len_ms": 260},
    {"role": "attack", "find": ["wood shaker"], "gain_db": -4}
  ]},
  "coin": {"kind": "ui", "takes": 6, "layers": [
    {"role": "body", "find": ["coin flip", "coins"], "tune": 81}
  ]}
}
```

- `find` searches file names. See what a library holds with `kinearc sfx library search <folder> <word>`. `file` takes your own recording.
- Roles are `attack`, `body`, `tail` and `sweep` (whooshes).
- `tune` moves a sound with a clear pitch onto a note of the song (MIDI number). Sounds without a clear pitch stay as they are, and the report says how many were tuned.
- Choose sounds that belong to the world on screen: water, wood and cloth for a sea scene, keys and paper for an office. Two or three families are enough for one piece.

## 3. Build and place
`events.json` lists what happens and when: `[{"sound": "land", "time": 1.5, "main": true, "pan": -0.2}]`. Mark only the moments that carry the story as `main`. Every event needs something visible.

```bash
python scripts/kinearc_cli.py sfx build sounds.json --library <folder> --events events.json --out_dir out/sfx
python scripts/kinearc_cli.py sfx check out/sfx/cues.json
```

Each take is cut from a different hit in the recordings, so repeated events do not sound identical. `different_takes` lower than `takes` means the search found too few recordings: add another word or file. `bank.json` keeps the source of every take for licence questions.

The page in the output folder plays every take. The owner chooses by ear; the commands only find technical faults.

## 4. Balance
`kinearc sfx-balance` sets each effect against the music under it, keeps effects 7 to 18 dB under speech when `--voice` is given, and puts them all in one small room (`--room`). Levels: `soft` for narration and calm pieces, `medium` as a start for music-led pieces, `strong` when effects carry the action.

`still_covered` lists effects that the music hides. Move the event, choose a brighter layer, or remove it. Making it louder is the last option.

## 5. When the owner says it sounds wrong

| They say | Try first |
| :--- | :--- |
| Cheap, like a synth | Replace the synthetic layer with a recording; remove tones from the body |
| Machine gun | More takes from more recordings, fewer events |
| Does not belong | Same `--room` for all effects, sources from one family, `tune` for the pitched ones |
| Weak | Shorter attack layer a little louder, body with more low end, then `--level` one step up |
| Too busy | Drop effects on small movements and keep the ones on contacts |
