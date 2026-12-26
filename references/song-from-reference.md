# A Song at the Level of a Reference

How to get an original track that feels as good as a professional one, and how to prove the difference to yourself. Commands need FFmpeg and numpy only.

An AI cannot hear. Every number here sorts takes and finds faults. The owner decides by ear.

## 1. Measure the reference

```bash
python scripts/kinearc_cli.py ear map reference.mp4
python scripts/kinearc_cli.py ear notes reference.mp4
```

`sound_map.json` holds tempo, hits per band, a 16th-note grid, loudness per second, near-silence and how much the bars repeat. Pass `--bpm` when you know the tempo. The estimate can be off by a factor of two.

Measured on one professional 31 s motion-graphics track, as an example of what the numbers tell you:

| Measure | Value | What it means |
|---|---|---|
| Energy below 120 Hz | 63% | The bass carries the song |
| Energy above 3 kHz | under 2% | This is why it does not tire the ear |
| Peak over average | 13 dB | Hits stay sharp; heavy compression would flatten them |
| Loudness, quiet to loud seconds | over 10 dB | The song breathes |
| Similarity between bars | 0.27 | Almost nothing repeats; it is written to the picture |
| Stereo difference | 19 dB below centre | Close to mono |

The last two rows explain why library loops feel wrong next to it: they repeat and they are wide.

## 2. Learn it by copying it

`ear copy` rebuilds the recording from short and long tone grains. It is a way to calibrate your measurements against someone's ear:

```bash
python scripts/kinearc_cli.py ear copy reference.wav copy.wav --detail 40
python scripts/kinearc_cli.py ear compare reference.wav copy.wav --clone
python scripts/kinearc_cli.py ear abx reference.wav copy.wav --out test.html
```

- Matching energy per band is not enough. An early copy had the right energy and the wrong phase in the bass, and it was recognised at once.
- At `--detail 16` the copy was still recognised. At `--detail 40` it was accepted as close. By then it stores about as many values as the recording has samples, so it is an encoding of that recording. It contains no notes you can change, and it is not yours to publish.
- The listening page includes questions where both sides are the same file. Without that control, a score means little.

To understand the parts, separate them in this order: kick, melody line, bass, held notes, then noise for hats and claps. Listen to each part alone. The bass line and the melody from `ear notes` are enough to study the phrasing.

## 3. Write a new song

```bash
python scripts/kinearc_cli.py song example score.json
python scripts/kinearc_cli.py song build score.json --out_dir out/song --match reference.wav
```

The score uses beats and MIDI notes. Write your own key, melody, bass line and drum pattern. `--match` moves the band balance and the loudness curve toward the reference by a few dB. It never reads its notes.

What carried over from the reference and made the result work:

- **The curve of the song.** Decide loudness and density per section first: a small opening, the first bass at about 4 s, a stretch where the melody is alone, the full section, near silence, the biggest hit, a long tail that leads back to the start.
- **Bass that speaks and then stops.** Notes that slide, followed by a gap that the lead answers.
- **Few sounds.** Four to six parts, each with its own range.
- **Endings on purpose.** The last hit rings out for about 3 s. An abrupt end or a fade in the middle of a phrase was rejected every time.
- **The bass ducks under the kick** for about 70 ms.

Clap and hat made from noise are the weakest code-made sounds. Set `"samples": {"clap": "clap.wav", "hat": "hat.wav"}` with recorded one-shots you may use commercially.

Check the result:

```bash
python scripts/kinearc_cli.py ear compare reference.wav out/song/song.wav
python scripts/kinearc_cli.py ear overlap .kinearc_analysis/notes.json out/song/notes.json
```

Aim for band differences within about 1 dB and a similar level curve. `overlap` exits with an error when notes and rhythm are still close to the reference. A pass does not clear the song legally. In our finished song, 9% of the melody notes shared time and pitch, and no five-note shape was shared.

## 3b. Raising code music to DAW grade (VST3 + Pedalboard + dry one-shots)

Pure sine-stack synthesis (`np.sin`, `scipy` filters) can match band balance and timing, yet still sounds thin or game-like next to a commercial DAW mix. To cross that gap without opening a DAW GUI while keeping `hits.json` 100% locked:

Choose the way by the machine (`kinearc doctor` shows the GPU). Start at the top and move down only when a step cannot run:

| Way | One-shots | Synth | Needs |
| :--- | :--- | :--- | :--- |
| 1. Main | A local AI model through `local-ai-forge` | Surge XT | A GPU with 8 GB or more |
| 2. Alternative | The same model on Google Colab | Surge XT | A Google account; ask the owner first |
| 3. Alternative | Licensed packs or your own recordings | Surge XT | CPU only |
| 4. Fallback | None, or your own samples | `kinearc song` | CPU only, nothing to install |

Ways 3 and 4 need a reason in `song_sources.json`, and the owner is told. The machine being too weak is a good reason; being quicker is not.

1. **Host real VST3 instruments from Python via Spotify `pedalboard`.** Install a free open-source synth such as Surge XT (`winget install --id SurgeSynth.SurgeXT`) and load it with `pedalboard.load_plugin(...)`. On Windows, point directly to the inner binary inside the `.vst3` bundle (for example `.../Surge XT.vst3/Contents/x86_64-win/Surge XT.vst3`), not the outer folder. Measure a glide before you trust it: with the pitch-bend range parameters set to `12 semitones`, a full bend in our Surge XT setup still moved only 2. For longer glides, render a steady note and resample it at a changing speed.
2. **Blend VST3 bodies with audited dry one-shots.** Pairing a 3-voice wavetable/analog VST3 lead (~30-35%) with a pitched dry wooden/mallet one-shot (~65-70%) keeps both analog width and organic attack. Generate dry one-shots locally (`stable-audio-3-medium` via `local-ai-forge`, prompting for `single`, `dry`, `no reverb`) or pull from licensed packs. Always audit pitched one-shots for fundamental MIDI pitch and **tonality clarity >= 0.8** (reject multi-note chord stabs when you need a single note), and resample 44.1 kHz samples cleanly to 48 kHz.
3. **Process per stem with `pedalboard`.** Give each stem its own channel strip (HPF/LPF, gentle low-mid 120-250 Hz glue on bass/chords, subtle chorus/delay/reverb, strict mono below 110 Hz, kick-to-bass sidechain ducking around 70 ms, and macro volume automation across sections so quiet passages breathe and drops open up).
4. **Preserve transient punch on the master bus.** Keep `<120 Hz` mono, lift stereo air lightly above 4 kHz, use a slow-attack glue compressor (`attack_ms=25-32`, low ratio ~1.6-2.0) so kick and clap peaks are not flattened, and finish with a transparent limiter at `-1.0 dBFS` around `-14.5 dB` RMS.
5. **Write down the sources.** List every part and its layers in `song_sources.json` and run `kinearc song-check song_sources.json` before anyone listens. Format: the head of `scripts/song_sources.py`.
6. **Optional DAW handoff.** Export the same score as Standard MIDI File Type 1 (`.mid`, multi-track with RPN +/-12 semitone pitch-bend ramps) whenever the owner wants to swap in DAW presets in REAPER, Ableton Live, or Logic Pro.

## 4. When you use a music model instead

- Name the genre, tempo, instruments and pattern in about 60 words. Prompts that told a story or listed many objects lost the bass.
- "Sparse, lots of space" produced songs with holes. Ask for few instruments and a continuous pulse.
- Do not trust a pattern you guessed. Our first prompt asked for claps on beats 2 and 4 while the reference had one clap every four beats.
- Letting an audio model replay your own sketch glues the sounds together. A light pass (about 25% change) keeps the arrangement. Around 45% still follows it. At 62% the level curve broke and the song felt untidy.
- Put 0.5 s of silence before the sketch. Without it the first hit was lost and the output ran 40 ms early.
- Do not feed someone else's recording to a model for work you will publish, and check the model's licence for commercial use.
- When a take is chosen, extend that take from its own material. Generating a longer one from the same prompt gives another song.

`local-ai-forge` runs such models. See `references/hardware-tiers.md`.

## 5. Sound effects over a song

Write cues from the same hit times as the animation, tuned to the active chord progression of the song (see `references/sound-effects.md` for hybrid harmonic SFX, pocket density, and transient shaping). Then run:

```bash
python scripts/kinearc_cli.py sfx-balance --song out/song/song.wav --cues cues.json --out_dir out/mix --level medium
```

Each sound gets one steady level that stands clear of the song in its own best band, while `sfx-balance` carves only the `280-3500 Hz` mid band (keeping `<280 Hz` kick and bass untouched). Mark the hits that carry the picture with `"main": true`.

- `soft` is easy to miss on a phone; `medium` is the default starting point for music-led pieces; `strong` puts effects level with the song.
- A low thump hides under the kick however loud it is. Add a short bright attack layer to it.

Mux without touching the picture. The volumes are already set, so skip `cues.json` here:

```bash
ffmpeg -i video.mp4 -i out/mix/mix.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 256k final.mp4
```
