# Style Profile: 3D Technical Breakdown & Route Map (`3d-breakdown-and-map`)

**Best for:** Product teardowns, hardware exploded views, physics cutaways, and geographical journey stories.

## Visual DNA
- **Real 3D Assets Only (No Crude Primitive Placeholders):**
  - **Exploded Hardware Breakdown:** Load real multi-part `.glb` CAD/AI assets (`kinearc asset3d from-image` or Blender) in `kinearc-glb3d.js` or headless Blender EEVEE/Cycles (`kinearc blender --eevee`), animate clean vertical/axial layer separation, and overlay crisp DOM/SVG leader lines (`mountCalloutSVG` from `kinearc-stage-dom.js` — zero cluttered labels).
  - **Cartographic / 3D Route Journey:** Use clean topographic contours, restrained muted map palette, crisp animated SVG Bézier route trace, start/end pins with distance & time telemetry, and an editorial ink verification stamp on arrival.
- **Lighting & Finish:** Grounded three-point key/rim lighting (`AgX - Medium High Contrast` in Blender), matte/brushed materials, zero plastic neon glow.

## Pacing & Audio
- **Pacing Profile:** `human-explainer` or `cinematic` (`6–10s` slow deliberate orbital camera reveals, damped spring easing).
- **Audio:** Subtle documentary/cinematic ACE-Step score (`85–102 BPM`, 2–3 instruments, looped via `kinearc media sfx-loop`) + precision mechanical clicks, air whooshes, and low damped thuds (`sfx_duck: true`, `0.18–0.26`).
