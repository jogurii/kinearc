# Sound Effects That Do Not Sound Synthetic

Used by every workflow. Effects sound cheap mostly for three reasons: they are made of pure tones, the identical file plays again and again, and each one seems to sit in a different room. The steps below deal with each.

## 1. Choose a source
Match the source to the visual style:
1. **Hybrid harmonic + physical (graphic, UI, pixel, and motion-led pieces):** Render musical UI ticks, bounces, chimes, and letter hits through a tuned VST3 bank (`Surge XT` via `pedalboard`) locked to the **active chord progression per second**, not one static scale, so cues form a clean counter-melody. Pair with dry physical one-shots (water, wood, crunches, air whooshes, rotated across takes) where real physical weight is needed. `kinearc sfx-hybrid` builds these: see section 1b.
2. **Recordings (realistic, talking-head, and 3D pieces):** A folder of licensed or CC0 sounds (`kinearc sfx library`), or your own phone recordings of paper, wood, cloth, keys, and water. Read the licence of the library.
3. **AI foley** through the optional `local-ai-forge` skill (`kinearc sfx batch`), dry and short (ask for 3-4 s, trim). Avoid AI laughs, sighs, and shrill chimes.
4. **Synthesis** (`kinearc sfx-pack`) for retro games, minimal interface clicks, or a CPU-only machine with nothing else. Say so in the report.

## 1b. Hybrid sounds from one file
`python scripts/kinearc_cli.py sfx-hybrid sounds.json --out_dir out/sfx` reads the chords of the song and the layers of every sound, and writes the sounds with a `cues.json` for `sfx-balance`. `--help` shows the format. Three kinds of layer: `tone` (a synth note from the chord that sounds then), `file` (a dry recording, another `hit` each time) and `grains` (many tiny hits that get denser until they land, for dots, sand or paper that stream together).

- Give tones to contacts of the hero, recordings to weight, grains to things that gather. One hit needs two or three layers.
- When the song already plays a note on a hit, the effect there is often covered. Leave it out, or use `highpass` and `bright` to put a click above the song.
- Keep grains sparse, 60 to 170 per second. Thousands sound like noise and come out louder than the song.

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

## 4. Balance, transient shaping, and 3-band frequency carving
`kinearc sfx-balance` sets each effect against the music under it, keeps effects 7 to 18 dB under speech when `--voice` is given, and puts them all in one small shared room (`--room`). Levels: `soft` for narration and calm pieces, `medium` as a start for music-led pieces, `strong` when effects carry the action.

- **3-band frequency carving (default in `kinearc sfx-balance`):** Instead of ducking the full music mix, `sfx-balance` splits the song with zero-phase crossovers at `280 Hz` and `3500 Hz`. Sub-bass and kick (`<280 Hz`) stay **100% untouched (0 dB ducking)**, only the `280-3500 Hz` presence band carves dynamically when effects fire, and `>3500 Hz` dips lightly (`30%` of the mid carve). Pass `--fullband` only when you explicitly want old whole-mix ducking.
- **Curate pocket density:** Aim for roughly 50 to 95 strong hero and rhythmic-pocket cues per 30 seconds on energetic pieces (fewer on narrated explainers). Thin out rapid micro-bursts so the track breathes, and give quiet or silent pauses expressive cues.
- **Shape transients before raising gain:** Boost the first 10-14 ms attack (+3 to +4 dB), tighten sustained tails on UI hits, carve a gentle `-2.5` to `-3.0 dB` notch around `1.45 kHz` on the SFX bus when competing with a lead melody, and pan micro-accents wider (`+/-0.4` to `+/-0.6`) to keep the center clear for kick, bass, and lead.
- **One level per sound:** all cues with the same `sound` share one level and move at most 3 dB around it, so two landings in a row never jump. `main` hits sit at least 5 dB above the loudest other effect. Give related takes the same `sound` name, and keep `main` rare.
- **`still_covered`** lists effects that the music still hides in the finished mix: below 0 dB in their clearest band, or below 6 dB for a `main` hit. `kinearc check --cues out/mix/cues_balanced.json` fails on them. Move the event, choose a brighter layer, or remove it. Making it louder is the last option. Verify the final mix across frequency bands and by ear.

## 5. When the owner says it sounds wrong

| They say | Try first |
| :--- | :--- |
| Cheap, like a synth | Replace the synthetic layer with a recording; remove tones from the body |
| Machine gun | More takes from more recordings, fewer events |
| Does not belong | Same `--room` for all effects, sources from one family, `tune` for the pitched ones |
| Weak | Shorter attack layer a little louder, body with more low end, then `--level` one step up |
| Too busy | Drop effects on small movements and keep the ones on contacts |
