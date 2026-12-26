# Where pictures and sound come from

Best source first. Stop at the first one that works.

## Asset Sourcing Ladder
Stop at the first rung that produces an authentic, cohesive asset:
1. **Real / Curated:** User talking-head video, real voice recordings, authentic SVG logos/icons, CC0 illustrations, Sonniss GDC foley (`kinearc sfx library ... auto`).
2. **Generated Media + Clean Prep:** Cohesive 2D illustrations via local ComfyUI (`kinearc comfy run <workflow> --out <dir> --prompt "..."`, auto-unloads VRAM) cleaned with `kinearc media cutout in.png out.png --outline 0 --no-shadow` (CIE Lab flood-fill + edge despill) and animated via `mountPuppetLayer()`, OR real `.glb` 3D props via `kinearc forge3d` (multi-view `sheet-split` + `views-to-3d`, `mesh-clean`, `mesh-paint`, `mesh-variant`, `rig-chains`, `brick-export`/`brick-kit`) / `kinearc asset3d` / Blender.
3. **HTML/CSS + SVG Motion (`assets/craft/kinearc-stage-dom.js`):** Use code for **layout, Chromium subpixel editorial typography, animated SVG charts/routes/callouts, UI cards, camera parallax, and smooth `0.55–0.65s` transitions** — never draw human characters, animals, or vehicles out of primitive `ctx.arc` circles or Blender spheres.

## Audio Ladder
One audio architecture across `narrated`, `footage`, and `music-led`:
1. **BGM:** For custom or beat-locked music, render stems through a VST3 synth (`Surge XT` via `pedalboard`) blended with audited dry one-shots from a local AI model (`local-ai-forge`; weaker machines follow the order in section 3b) and optional `.mid` DAW handoff (`references/song-from-reference.md`, section 3b). For narrated/footage beds, use licensed/CC0 tracks or 2-3 instrument AI BGM via `local-ai-forge` (`kinearc bgm ai`). Use pure-code `kinearc song` as CPU-only fallback.
2. **SFX:** For graphic, UI, pixel, and motion pieces, pair chord-aware VST3 harmonic cues with curated dry physical one-shots. For realistic, talking-head, and 3D pieces, use real recordings (`kinearc sfx library`) or dry AI foley (`local-ai-forge`). Use `kinearc sfx-pack` as CPU-only/retro fallback (`references/sound-effects.md`).
3. **Mix & Master:** Run `kinearc sfx-balance` (3-band frequency carving by default: keeps `<280 Hz` bass untouched at 0 dB ducking while carving `280-3500 Hz` for SFX or speech, plus shared `--room`), then finalize at `-1.0 dBFS` true peak (`pedalboard` limiter or `kinearc audio mix --loudnorm`).
