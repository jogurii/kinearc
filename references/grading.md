# Color Grading, LUTs & Cinematic Looks

kinearc grades in two places, and both read the same `.cube` file:

1. **In the browser, before encode:** `assets/craft/kinearc-grade.js` is the finishing pass for Three.js scenes. It works on the float HDR frame, so the grade has no 8-bit banding and shows up in style frames and in the Workbench.
2. **In FFmpeg, after render:** `kinearc grade apply` runs `lut3d` on any MP4 or PNG (DOM/HTML scenes, talking heads, camera footage, Blender plates).

A look is a JSON file. Its `color` block is baked into a 33³ `.cube`. Its `optics` block (halation, aberration, vignette, grain) is drawn by the browser pass, or approximated by FFmpeg `vignette` and `noise` on the FFmpeg path.

## Commands

```bash
python scripts/kinearc_cli.py grade build assets/looks/*.json          # look.json -> look.cube
python scripts/kinearc_cli.py grade apply assets/looks/film-hangat.json in.mp4 out.mp4 [--no-optics]
python scripts/kinearc_cli.py grade match --ref ref.mp4 --src render.mp4 --out looks/match-ref --strength 0.8
python scripts/kinearc_cli.py grade stats ref.mp4 out.mp4                # CIELAB mean/std per video
python scripts/kinearc_cli.py grade selftest
```

`apply` rebuilds the `.cube` from the JSON first, so edit the JSON and never the `.cube`. A look made by `match` has no `color` block. Its `.cube` is the source and `build` leaves it alone.

## Bundled looks (`assets/looks/`)

| Look | Character | Optics |
| :--- | :--- | :--- |
| `netral` | Identity LUT, the ungraded baseline for comparisons | none |
| `kabut-dingin` | Cool white balance, saturation 0.6, faint teal shadows, lifted blacks | light halation, vignette, fine grain |
| `bleach-bypass` | Saturation 0.45, contrast 1.45, silver highlights | strong vignette, grain |
| `film-hangat` | Warm, teal-green shadows, cream highlights, faded blacks | strong red halation, coarse grain, slight aberration |

They were tuned on a blue car in a gray misty forest. On a scene that is already warm or saturated, render a style frame before trusting the name.

## Look JSON

```json
{
  "name": "Film Hangat",
  "color": {
    "exposure": 0.0,            // stops, linear gain
    "temperature": 0.8,         // + warm / - cool
    "tint": -0.08,              // + magenta / - green
    "contrast": 1.12,           // S-curve around pivot, 0 and 1 stay fixed
    "pivot": 0.4,
    "cdl": { "slope": [1,1,1], "offset": [0,0,0], "power": [1,1,1] },
    "saturation": 1.0,          // Rec.709 luma preserving
    "split": { "shadows": [0.15,0.35,0.35], "highlights": [1.0,0.72,0.45], "amount": 0.22, "balance": 0 },
    "fade": 0.06,               // lifts black
    "highlight_rolloff": 0.04   // pulls white down
  },
  "optics": {
    "halation": 0.45, "halation_radius": 14, "halation_threshold": 0.8, "halation_color": [1.0, 0.32, 0.12],
    "chromatic": 0.0025, "vignette": 0.3, "grain": 0.045, "grain_size": 1.8
  }
}
```

(Comments are for this page only. Real files are plain JSON.) Every key is optional, and an empty `color` gives an identity LUT. Order of operations: exposure and white balance in linear light, then back to sRGB, S-curve, CDL, saturation, split toning, fade/rolloff. Split tones shift hue only (the tint's luma is subtracted), so they do not brighten the image.

## Browser finishing pass (Three.js)

The scene renders into a linear HalfFloat target with **no tone mapping and no OutputPass** in its composer. The finishing pass does tone mapping itself, after motion-blur accumulation:

```js
import { createFinishPass, loadLook } from './kinearc-grade.js';   // needs 'three' in the import map

renderer.toneMapping = THREE.NoToneMapping;       // the finish pass applies ACES
const finish = createFinishPass({ width: W, height: H, exposure: 0.72, fps: 30 });
const { look, lut } = await loadLook('./looks', 'film-hangat');   // fetches film-hangat.json + .cube
finish.setLook(look, lut, { optics: true });

function renderAt(t) {
  // ...render sub-frames into an HDR accumulation target (see references/3d.md)...
  finish.render(renderer, accum.texture, t);   // CA -> halation -> ACES -> sRGB -> LUT -> vignette -> grain -> dither
}
```

- Copy the look's `.json` and `.cube` next to the scene. The pass fetches them over the render server.
- Grain is seeded by `round(t * fps)`. It changes every frame, and a re-render gives the same frame bit for bit.
- `setLook(look, null)` turns the LUT off. `{ optics: false }` keeps only the color grade, which is what the parity check below needs.
- Create the WebGL renderer with `preserveDrawingBuffer: true`, so the capture reads the finished frame.

## Gate 2: choose the look from style frames

Make one small scene file per look (set `window.SHOT_CONFIG = { look: '<name>' }` before the scene module) and render the same timestamps with `kinearc stills` (add `--width 1080 --height 1920` for a 9:16 `.html` scene, otherwise it renders 1920×1080). Put them side by side and let the owner pick, one layer at a time, as with type and palette. Report numbers with the frames: mean luma, luma standard deviation (contrast), mean saturation, mean B−R (warmth). On a gray scene a look can read as "barely changed" even when the numbers moved.

## Matching a reference video

`grade match` samples 12 frames from each video, measures per-channel mean and standard deviation in CIELAB, and bakes the move (scale clamped to 0.5–2×, blended by `--strength`) into a LUT. Pass `--src` as an **ungraded** render of your own scene, and trim `--ref` to the part whose look you want (`ffmpeg -ss 8 -t 12`). Check the result with `grade stats`. At strength 0.8, the matched mean should land about 80% of the way from source to reference.

It matches overall tone and color balance only. It cannot copy lighting, lenses or composition. A reference that belongs to someone else is for measuring only and is never reused in the output.

## Verification

| Check | How | Pass |
| :--- | :--- | :--- |
| Browser and FFmpeg agree | Ungraded still (`look: 'none'`) through `grade apply --no-optics --interp trilinear`, compared with the same still graded in the browser with `optics: false`: `ffmpeg -i a.png -i b.png -lavfi "[0:v]format=rgb24[a];[1:v]format=rgb24[b];[a][b]psnr" -f null -` | ≥ 48 dB (about 51 dB measured; the browser dither accounts for most of the gap) |
| Identity is identity | `netral` against no LUT | ≥ 60 dB |
| Deterministic | Render the same still twice | PSNR `inf` |
| Grain is alive | Difference between two consecutive frames in a flat area | clearly above the no-grain look |
| Match moved | `grade stats ref src matched` | mean L, a, b move toward ref |

## Pitfalls

- FFmpeg grades an already compressed 8-bit file, so heavy looks can band in skies. Grade in the browser when the scene is WebGL, and use FFmpeg for footage and DOM scenes.
- LUT input is display sRGB after ACES. A `.cube` from Resolve or a camera vendor that expects log footage (S-Log3, LogC) will look wrong here. Only use display-referred (Rec.709/sRGB) creative LUTs.
- On Windows, `lut3d=file=C:/...` breaks on the drive colon. `grade apply` runs FFmpeg from the `.cube` folder and passes a bare file name.
- Additive accumulation with `THREE.AdditiveBlending` multiplies by source alpha, which squares the per-sample weight and turns the image almost black. Use `CustomBlending` with `OneFactor`/`OneFactor`.
