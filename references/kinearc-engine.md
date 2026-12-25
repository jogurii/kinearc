# `kinearc` Native HTML/Canvas Engine & CLI Reference Guide

Use this guide when authoring, validating, previewing, or exporting deterministic HTML, SVG, 2D `<canvas>`, GSAP, WAAPI, or Three.js WebGL scenes through the unified `kinearc` CLI (`scripts/kinearc_cli.py`).

---

## 1. Prerequisites

* **Node.js `24+`:** Required by the native `engine/render.mjs` WebCodecs/CDP capture pipeline.
* **Browser (`Chrome` / `Edge` / `Chromium`):** Auto-discovered on Windows, macOS, and Linux, or set explicitly via `CHROME_PATH`.
* **FFmpeg & FFprobe:** Required on `PATH` for muxing, audio ducking, and video probing.
* **Python `3.9+` (`opencv-python`, `numpy`):** Required for the CV motion toolkit, workbench UI, and manifest validation.

Verify your host setup anytime:

```bash
python "<skill_dir>/scripts/kinearc_cli.py" doctor
python "<skill_dir>/scripts/kinearc_cli.py" doctor --json --strict
```

---

## 2. Project Layout & `kinearc.project.json` Schema

Organize multi-scene deliverables cleanly with a root `kinearc.project.json` manifest:

```text
my-project/
├── kinearc.project.json
├── scenes/
│   ├── 01_hook.html
│   └── 02_cta.html
└── audio/
    ├── voice.wav
    ├── bgm.mp3
    └── cues.json
```

### `kinearc.project.json`

```json
{
  "fps": 60,
  "width": 1920,
  "height": 1080,
  "scenes": [
    { "path": "scenes/01_hook.html", "duration": 3.5 },
    { "path": "scenes/02_cta.html", "duration": 2.5 }
  ],
  "audio": {
    "voice": "audio/voice.wav",
    "bgm": "audio/bgm.mp3",
    "sfx": "audio/cues.json",
    "voice_vol": 1.0,
    "bgm_vol": 0.35,
    "video_vol": 1.0,
    "fade_out": 1.5,
    "keep_video_audio": false
  }
}
```

* **`fps`, `width`, `height`:** Base logical canvas dimensions and target frame rate (default `1920×1080 @ 60`). Scaled pixel dimensions are automatically clamped down to even integers (`>= 2`) for H.264 `yuv420p` compatibility.
* **`scenes`:** Non-empty list of relative/absolute `.html` paths or `{ "path", "duration" }` objects (`"file"`, `"src"`, `"html"`, and `"total"` aliases are also supported). Every path is validated before Chromium launches.
* **`audio` (optional):** Omit or pass `null` when silent. When provided, `"voice"`, `"bgm"`, and `"sfx"` (`cues.json`, e.g. `[{"file": "sfx/pop.wav", "time": 1.2, "volume": 0.85}]`) resolve relative to the manifest directory and pass directly into `audio_mix.py` auto-ducking defaults.

---

## 3. Mandatory Deterministic Page Contract

Every HTML/Canvas/WebGL scene must be **100% time-driven** (never driven by `requestAnimationFrame` delta timers or wall-clock `Date.now()`) and expose:

1. **`window.kinearc = { totalDuration, ready, seek(t) }`:**
   * `totalDuration` (`number`): Total timeline duration in seconds (also set `window.TOTAL = totalDuration`).
   * `ready` (`Promise<void>`): Resolves once fonts, textures, images, and initial layout have settled (also set `window.ready = ready`).
   * `seek(t)` (`(t: number) => void`): Synchronously renders exact visual state at `t` seconds (also set `window.renderAt = seek`).
2. **Query Parameter Support (`?t=` & `?scale=`):**
   * `?t=<seconds>`: Seek immediately to `t` on initial load for still-frame inspection.
   * `?scale=2`: Scale `<canvas>` backing buffers (`canvas.width = W * S`, `canvas.height = H * S`, or `renderer.setPixelRatio(S)`) for crisp 4K (`3840×2160` / `2160×3840`) without changing logical coordinates.
3. **WebGL & Microtask Capture Rules:**
   * Initialize WebGL with `preserveDrawingBuffer: true` (e.g. `new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true })`) so CDP frame capture never reads a cleared backbuffer.
   * Complete all draw calls synchronously inside `seek(t)` / `renderAt(t)` so microtask-level capture after `seek(t)` always sees the completed frame.
4. **Synchronous `window.ready` Pre-Declaration for `<script type="module">` Scenes:**
   * `engine/render.mjs` checks `window.kinearc.ready` / `window.ready` right after DOM load. If an ES `<script type="module">` uses top-level `await` (e.g. `await document.fonts.ready` or `await loadAssets()`) before assigning `window.ready`, `render.mjs` may start before `window.renderAt` exists and capture frame `t=0` frozen for the entire video.
   * **Fix:** Declare `window.ready = new Promise(r => { window.__resolveReady = r; });` synchronously in a plain `<script>` BEFORE `<script type="module">`, attach `window.kinearc = { totalDuration, ready: window.ready, seek: renderAt }`, and call `window.__resolveReady()` only after all fonts, textures, and sprites finish loading.
5. **Single-Canvas Direct Capture Fast Path (~10x Faster 60fps Renders):**
   * When a scene mixes WebGL (Three.js) with 2D HUD overlays/captions, keep the WebGL `<canvas id="gl" style="display:none">` offscreen and composite `gl` + HUD onto one visible 2D `<canvas id="out">`. `engine/render.mjs` automatically uses its direct-canvas WebCodecs fast path instead of slow full-page CDP PNG screenshots.
   * A scene that loads shared files through `../../` needs the server root above it. Put its `kinearc.project.json` at that common root and give the scene path from there; `stills` on the scene file alone will time out.
6. **True Dual-Frame Compositing Transitions (Zero Black Void):**
   * Avoid hard cuts through flat black or static 2D overlays. Render outgoing (`bufA`) and incoming (`bufB`) shots simultaneously onto offscreen 2D canvases during the transition window (`0.55-0.75s`) and composite them with quartic/exponential curves (expanding portal mask with subtle depth dim and rim highlight, or diagonal page turn with soft cast shadow).

```html
<!doctype html>
<html lang="en">
<head><meta charset="utf-8" /><title>kinearc Deterministic Scene</title></head>
<body style="margin:0;overflow:hidden;background:#09090b;">
<canvas id="c"></canvas>
<script>
const q = new URLSearchParams(location.search);
const rawScale = parseFloat(q.get("scale") || "");
const S = Number.isFinite(rawScale) && rawScale > 0 ? rawScale : 1;
const W = 1920, H = 1080;
const canvas = document.getElementById("c");
canvas.width = W * S;
canvas.height = H * S;
canvas.style.width = "100vw";
canvas.style.height = "100vh";
const ctx = canvas.getContext("2d");

const TOTAL = 4.0;
const seek = (t) => {
  ctx.setTransform(S, 0, 0, S, 0, 0);
  ctx.clearRect(0, 0, W, H);
  ctx.fillStyle = "#09090b";
  ctx.fillRect(0, 0, W, H);
  // Deterministic math from `t` only
};

const rawT = parseFloat(q.get("t") || "");
const initialT = Number.isFinite(rawT) && rawT > 0 ? rawT : 0;
const ready = document.fonts.ready.then(() => seek(initialT));
window.TOTAL = TOTAL;
window.ready = ready;
window.renderAt = seek;
window.kinearc = { totalDuration: TOTAL, ready, seek };
</script>
</body>
</html>
```

---

## 4. Fast CLI Usage (`scripts/kinearc_cli.py`)

```bash
# 1. Verify runtime dependencies (Python CV, FFmpeg/FFprobe, Node 24+, Chrome/Edge)
python "<skill_dir>/scripts/kinearc_cli.py" doctor

# 2. Render storyboard still PNGs before full video export
python "<skill_dir>/scripts/kinearc_cli.py" stills \
  --scene scenes/01_hook.html \
  --out_dir .kinearc_analysis/stills \
  --times 0,0.8,1.6,3.0 \
  --scale 1

# 3. Render 1080p master MP4 from project manifest or standalone HTML scene
python "<skill_dir>/scripts/kinearc_cli.py" render \
  --project kinearc.project.json \
  --out out_1080p.mp4 \
  --crf 16

# 4. Export crisp 4K (3840x2160 for 16:9, or 2160x3840 for 9:16) with live JSON progress
python "<skill_dir>/scripts/kinearc_cli.py" render \
  --project kinearc.project.json \
  --out out_4k.mp4 \
  --scale 2 \
  --crf 16 \
  --json-progress

# 5. Launch the interactive Dual Live + MP4 Workbench UI
python "<skill_dir>/scripts/kinearc_cli.py" ui --project kinearc.project.json
```

### Motion Blur from Sub-Frames

The engine renders sharp frames. For real shutter blur, render at eight times the final rate and average half of each group, which equals a 180 degree shutter:

```bash
python "<skill_dir>/scripts/kinearc_cli.py" render --project kinearc.project.json --out sub.mp4 --fps 480 --crf 8
ffmpeg -i sub.mp4 -vf "tmix=frames=4,select='not(mod(n-3\,8))',setpts=N/60/TB" -r 60 -crf 16 -an blurred.mp4
```

Mux the audio afterwards. This takes eight times as many frames, so check the timing with a normal render first. With only two samples (`--fps 240`), fast objects show as doubled edges. Canvas scenes can instead draw several sub-times into one frame and average them, but only for the shots that need it. Pixel art usually looks better without blur.

`kinearc_cli.py` also forwards `extract`, `track`, `measure`, `verify`, `micro-audit`, `ear`, `song`, `sfx-balance`, `beat-sync`, `ui`, and `audio` directly to the corresponding `scripts/*.py` modules with all flags preserved.
