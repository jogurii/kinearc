# Finishing in ArtCraft (optional)

[ArtCraft](https://github.com/storytold) is a family of free, open-source desktop apps (Apache-2.0) that an agent can drive from the command line or inside the open window. Use it when the owner wants to edit the piece by hand, or needs every asset as its own file. kinearc works without it: scenes in code, `kinearc sfx-balance` and `kinearc render`.

Ask once per project, before Gate 2: "Should this be made in code, or in ArtCraft so you can open and change every layer?" Record a yes with `kinearc next <folder> --use artcraft`; from then on `next` prints the parts of this guide that belong to each step. `kinearc doctor` shows which apps it found. It looks in the folder named by `KINEARC_ARTCRAFT`, the default install folder and a folder called `ArtCraft` at the root of a drive.

## One owner per job

| Job | App | File to keep | Same job without ArtCraft |
| :--- | :--- | :--- | :--- |
| Illustration, characters, icons | VectorCraft | `.vectorcraft` | SVG in the scene |
| Photos, textures, covers | PhotoCraft | `.pcraft` | `kinearc media`, `kinearc cover` |
| Screens and interface layouts | FigCraft | `.figcraft` | HTML and CSS |
| Animating layers, titles, effects | EffectCraft | `.ecproj` | A scene with `seek(t)` |
| Cutting footage, order, transitions, subtitles | FilmCraft | `.fcproj` | `kinearc face`, the project file |
| Tracks, levels, stems | SoundCraft | `.scraft` | `kinearc sfx-balance`, `kinearc audio` |

3D stays in Blender. Making sounds stays where it was: recordings, `local-ai-forge` and Surge XT make the notes and effects, SoundCraft arranges them. LightCraft, LoopCraft and the other apps repeat a job from this table, so leave them out.

Do each job in one place. Once the mix is in SoundCraft, do not mix again with `sfx-balance`; once the cut is in FilmCraft, do not cut again in the project file. `kinearc check` still measures the result.

## Order of work

| Workflow | Order |
| :--- | :--- |
| `music-led` | song, VectorCraft or PhotoCraft assets, EffectCraft, SoundCraft |
| `footage` | FilmCraft cut, EffectCraft titles and inserts, SoundCraft, FilmCraft export |
| `narrated` | voice, assets, EffectCraft or coded scenes, SoundCraft, FilmCraft export |

A short `music-led` piece has been finished this way. The other two orders have only been tried in parts, so tell the owner that before choosing one.

The gates do not change. Exports from the apps are recorded like renders: `--done film --file <export>`, and `--fix "<their words>" --file <export>` for a small change. In EffectCraft the order inside a shot is: plain shapes, timing, look, sound, motion on the real hits, then blur, grain and glow. Show the owner each stage before the next one, and give every layer a name that says what it is.

## Sound

Music, voice and effects each get their own track in SoundCraft, one track per kind of sound. Leave the master below -1 dB, bounce the mix and the stems (`file.bounce_mix`, `file.bounce_stems`), and place the mix in FilmCraft or EffectCraft. SoundCraft does not set a loudness target by itself: export from FilmCraft with `"loudnessLufs": -14`, or run the mix through `kinearc audio mix --loudnorm`. For an approval step, give the mix as `--file`.

A song made with Surge XT keeps its flow (`references/song-from-reference.md`, section 3b, steps 1 to 3): Surge XT plays the notes and `pedalboard` shapes each stem. The change is at the end. Skip the master in step 4, save the stems separately and set levels and master in SoundCraft, so the limiter runs once. The levels of the song the owner approved are the starting point.

## From one app to the next

| From | To | How |
| :--- | :--- | :--- |
| VectorCraft, PhotoCraft | EffectCraft | Export `.psd`, then `file.import` with `"importAs": "composition"`: every layer stays separate. `.svg` and `.vectorcraft` arrive as one flat picture |
| A coded scene | EffectCraft, FilmCraft | `kinearc layers`, below |
| EffectCraft | FilmCraft | `render --format prores --prores 4444 --channels rgba` for titles over footage, H.264 for a full picture |
| SoundCraft | EffectCraft, FilmCraft | The bounced mix as WAV |

A PSD holds pixels. Draw at the largest size the layer reaches on screen.

## Coded scenes as separate clips

```bash
python scripts/kinearc_cli.py layers --project my-piece/kinearc.project.json --out_dir my-piece/clips [--scale 2]
```

It waits for the same approvals as a full render, and `--draft` makes half-size pieces before that. Each piece becomes a transparent ProRes 4444 `.mov` or a `.png`, ready for FilmCraft and EffectCraft. Pieces that did not change are not rendered again. The scene lists them from bottom to top and draws only the one named in `?only=<id>`:

```js
window.kinearc.layers = [
  { id: "shade", start: 0, end: 10, still: true, data: 1 },
  { id: "title", start: 0, end: 3, data: title },
];
```

`data` is everything the piece depends on besides the code. Without a list the scene becomes one clip. Scenes from `kinearc face compose` have the list already. A piece that blends with the picture below it, such as a grade, cannot be split off.

## Folder that shows how the piece was made

```
my-piece/
  assets/    one editable file per asset
  clips/     transparent clips from `kinearc layers`
  motion/    .ecproj
  edit/      .fcproj
  sound/     .scraft, the recordings and stems/
  stages/    01_storyboard.mp4, 02_look.mp4 ... one per approval
  ASSETS.md  one row per asset: file, app, where it came from, licence, AI model if one was used
```

Fill `ASSETS.md` when the asset is made. The folder proves the process and that the owner holds the working files. It does not prove that no AI was used, so never present it that way.

## Driving the apps

Each app has a `<app>-cli` program beside it. `commands` lists everything it can do and `describe <id>` prints the parameters; VectorCraft has no `describe`, so search the JSON from `commands`. `<app>-cli mcp` connects an agent.

- **Without a window** the CLI opens the project file, runs a list of commands and saves. Do not have the same file open in the window at that moment.
- **In the open window**, start the app with `--control <port>` and send commands with `--bridge 127.0.0.1:<port>`. FilmCraft also needs `FILMCRAFT_CONTROL_TOKEN` (64 random hex characters) set for both programs. Check for unsaved hand edits before changing anything.
- **SoundCraft positions are samples** when given as a number: 3 seconds at 48 kHz is `144000`. `3` means the third sample and gives no error.
- **FilmCraft** places clips in seconds (`timeline.place`) but trims and keyframes in frames or ticks (254016000000 per second). Subtitles only appear in the file with `"burnCaptions": true`. Export finishes before the command returns with `"wait": true`.
- **VectorCraft** stops the whole list at the first wrong command and writes nothing. New shapes get a black outline unless it is turned off with `paint.setStroke`.
- **EffectCraft** opens its demo project when no `--project` is given, so begin a new piece with `file.newProject`. It renders with `render --project file.ecproj --comp <name>`. With motion blur, render a long shot in parts: memory runs out otherwise.

The apps are young. After every export, measure length, size and sound with `ffprobe` and `kinearc check`, and look at frames.
