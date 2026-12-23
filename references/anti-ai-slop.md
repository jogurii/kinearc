# Anti-AI-Slop Visual & Tactile Audio Craft Directive (`kinearc` v3.0)

> **Scope:** Pair this guide with `references/design-system.md` (the 4-gate workflow & Asset Sourcing Ladder). This document specifically covers **WebGL2 product-promo archetypes (`assets/craft/kinearc-gl3d.js`)** and **declarative `@cue` tactile foley (`kinearc_cli.py autocue`)**.

AI-generated motion graphics fail when they fall back on programmer-art defaults: sterile indigo/mint neon gradients, synthwave perspective floor grids, repetitive centered cards, unlit 3D polygons, dense unreadable developer dashboards, and dead or noisy synthetic beeps.

Every scene authored with `kinearc` follows this directive so the output looks and sounds indistinguishable from top human motion-design houses (Apple Keynotes, Google Gemini launches, Linear, Stripe, Teenage Engineering).

---

## 1. The Ban List (Zero-Tolerance AI Slop Patterns)

1. **Banned Color Clichés:** Never pair default AI indigo/purple (`#6366f1`, `#6c8cff`) with neon cyan/mint (`#3ad29f`, `#00ffcc`) on dark navy (`#06070c`).
2. **Banned Backdrops:** Never draw retro synthwave vanishing-point floor grids or aimless neon dot clouds on every slide.
3. **Banned Framing Repetition:** Never repeat "Centered Title at Top + 3 Identical Translucent Boxes in the Middle" across consecutive scenes.
4. **Banned Fake Sci-Fi Telemetry:** Never plaster fake HUD corner brackets (`[ ]`) and `SYS // READY // 60 FPS` boilerplate onto every scene.
5. **Banned Silent UI Action:** Never animate a keystroke, button click, slider drag, card snap, or scene transition without a micro-timed tactile sound cue.
6. **NO Crowded Developer Dashboards (Negative Space Law):** Never dump tiny `12px` monospace codec flags, JSON braces, shader uniforms, or 15 badges per slide in promos or general tutorials. Give each moment **one clear visual idea and 2–6 readable words** so non-technical viewers understand every frame. How much Negative Space to leave depends on the beat type: see "Frame Fill by Beat Type" in `references/design-system.md` (60–75% for product hero beats).
7. **Banned Raw Sine-Wave Synth Slop (Tiered Audio Policy):** NEVER write crude raw sine-wave or unshaped white-noise beeps. Follow `references/hardware-tiers.md`: prioritize real recorded foley (`sonniss-gdc-2026`) and local AI audio (`ACE-Step-1.5` / `Stable Audio Open 1.0` on Tier 1+ GPUs), and use `kinearc`'s upgraded physical-model synth (`kinearc sfx-pack`, modal resonators + Karplus-Strong) as an official Tier 3 option for CPU-only machines, UI micro-clicks, and stylized retro cues.
8. **Banned Detached Hand-Typed SFX Timestamps:** NEVER hand-type timestamps into `cues.json` separately from scene animation code. Drive both visual hit/impact frames and `cues.json` from the same `@cue` directives (`kinearc autocue`) or shared `EVENTS` array, matched to the physical material/action on screen.
9. **Banned Repeated SaaS Card Templates:** NEVER repeat a "white rounded card with drop-shadow on left + bold 2-word colored headline on right over pale blue-white gradient" across consecutive scenes. Alternate visual scale, light/dark polarity, medium (full-bleed kinetic type, ComfyUI/CC0 illustration, 3D `.glb`, pixel/sprite-stack), and use continuous camera match-cuts (zoom-through, whip-pan, morph) instead of disconnected slide fades.
10. **Banned Heavy Neon Card Borders & Fake Clickable CTA Buttons:** Do not wrap every dialogue bar, caption, or badge in thick colored neon rectangular borders, and never put fake clickable rounded-pill UI buttons ("Subscribe", "Drop a Comment") in video endings where viewers cannot click them. Use clean editorial typography, soft hairline dividers, and staggered kinetic line reveals instead.
11. **Banned Raw ASR Captions & Unreadable Micro-Screenshots:** Never burn raw Whisper/ASR transcription directly onto video (breaks hyphens, splits numbers, introduces typos); always align clean script text via `kinearc captions`. For primary-source web/document screenshots on 9:16 mobile, crop out sidebars and zoom `~1.5x` into the proof passage so it stays legible at actual `360x640` phone scale, and hide persistent top HUD elements during full-screen POV inserts.
12. **Banned Twitchy Portrait Bobbing & Unmotivated Motion:** Avoid constant sine-wave vertical bobbing on talking-head portraits or character avatars. Keep portraits grounded and switch calm, subtle expressions only at genuine emotional beats.
13. **Banned Corner Chrome & HTML-Slide Layouts:** Never plaster monospace eyebrow tags (`01 / ...`, `SHOT 02 / ...`, `STYLE 01`), fake viewfinder timecodes (`00:00:01:00 | 60 FPS`), bottom-left footer notes, or bottom metric pills onto motion-graphic frames, and never default to website landing-page layouts (left headline+subtitle + right floating circle/card). In promos and showreels, compose full-bleed: giant kinetic typography and real Three.js/Blender/footage renders. Explainer and data beats may show windows, cards and charts when those are the subject. Fill targets for each beat type are in `references/design-system.md`.
14. **Banned Franken-Styles, Crude 2D-Fake-3D & Choppy Camera Motion:** Never mix 3-5 unrelated visual aesthetics inside one video, and never fake 3D cubes, impact bursts, or sliced warped letters with crude 2D canvas primitives. Lock one disciplined palette (such as a 3-ink editorial system) and font family before writing code. Keep camera, card, and typography movement at smooth **60fps Speed-Graph easing** (`easeOutQuint` snap-ins, `easeInQuart` exits, analytical damped springs, and 5-sample 180-degree shutter motion blur on whips/slams); quantize *only* risograph/film grain to 12fps if desired, never camera motion. On Tier 1+ GPUs, cut to local AI BGM (`Stable Audio Open 1.0` or `ACE-Step-1.5`) and punchy dry foley (`bgm_vol: 0.60-0.65`, foreground SFX `0.82-1.15` for music-driven edits) audited by ear, and inspect 4-6 transition frames across every cut before rendering the full MP4. See `references/motion-craft-taxonomy.md` for the full transition and motion craft grammar.

---

## 2. Four High-Craft Visual Archetypes

Pick **one** deliberate archetype per video using `assets/craft/kinearc-gl3d.js`:

### Archetype A — Radiant Pearl Minimalist & Midnight Portal *(Default for Human-First Consumer / Soft-Gradient AI-Product Showcases)*
- **Surface Palette:** Luminous pearl `#f6f7fb` / `#ffffff`, ink charcoal `#18181b`, muted violet-indigo accent `#635bff` / `#7c3aed`, warm rose-gold highlight `#ec4899` / `#f59e0b`, and contrasting Midnight Portal stages (`theme: "midnight"`, `#070611`).
- **Optical VFX:** Rack-focus blur reveals (`drawBlurRevealText`), continuous object morphs (floating 3D emblem $\rightarrow$ pill $\rightarrow$ card), luminous frosted porcelain cards (`drawPearlCard`), 2×2 selection bops (`1.075×`), and expanding radial Light↔Dark wipes (`drawPortalFlash`).
- **Responsive Viewport:** Pass `responsive: true` to `registerScene` so a single authored scene adapts smoothly between `16:9` widescreen (`1920×1080`) and `9:16` vertical (`1080×1920`).

### Archetype B — Obsidian Anodized Hardware
- **Surface Palette:** Deep carbon `#09090b`, machined graphite `#141417`, titanium ivory `#f4f4f5`, warm tungsten amber `#f59e0b`, optical ice `#38bdf8`.
- **Lighting & Depth:** 3-point tungsten/titanium WebGL2 PBR (`keyColor: [1.0, 0.86, 0.68]`) with planar floor reflection (`floorY: -1.35`, `reflectionAlpha: 0.18`).
- **UI & Texture:** `drawCraftBackdrop(ctx, W, H, t, { theme: "obsidian" })`, `drawMachinedPanel` with 1px top specular bevel, and `drawFilmGrain(ctx, W, H, t, 0.038)`.

### Archetype C — Precision Editorial Workshop
- **Surface Palette:** Warm graphite `#0c0c0e`, bone ivory `#fafaf9`, signal vermilion `#f97316`, emerald verification `#10b981`.
- **Choreography:** Asymmetric split-screen views, realistic vector cursor (`drawTactileCursor`) with click depression and shockwave rings, and word-staggered `drawKineticHeadline`.

### Archetype D — Optical Calibration Lab
- **Surface Palette:** Pitch `#050507`, brushed silver `#d4d4d8`, ruby indicator `#ef4444`, warm phosphor `#eab308`.
- **Details:** Precision ruled hairlines measuring live optical-flow vectors and Savitzky-Golay velocity curves.

---

## 3. Compositional Shot-Variety Law

Across a multi-scene `kinearc.project.json`, consecutive scenes MUST alternate scale and physical motion:
1. **Rack-Focus Emblem Reveal:** Floating 3D glass prism + bold 2–3 word blur-to-sharp reveal in open Negative Space.
2. **Spatial Container Morph:** Emblem stretches smoothly into an interactive pill and expands vertically into a clean 3-item card.
3. **Dynamic Feature Bop Grid:** Dynamic cycling headline above a clean 2×2 tactile tile grid (`1.075×` bop + rim highlight).
4. **Light ↔ Dark 3D Portal Transformation:** Velvet midnight backdrop with pulsing 3D WebGL2 sculpture transitioning via radial `drawPortalFlash`.
5. **Stacked Kinetic Statement:** Clean, high-contrast 3-word closer + lockup.

---

## 4. The 3-Layer & Breathable Tactile Audio Law (`kinearc_cli.py autocue`)

Great motion audio needs **breathing room (~35–45% clean open silence or ultra-soft `bgm_ambient.wav`)** so every sound hits cleanly:
- **Layer 1 (Anticipation / Swell):** `swell` (`sfx/harmonic_swell.wav`) or `swish` (`sfx/air_swish_fast.wav`) starting **30–40ms before** peak visual focus or card expansion.
- **Layer 2 (Crystal / Tactile Transient):** Feather-light `glint` (`sfx/crystal_glint.wav`), capacitive `tap` (`sfx/ui_tap.wav`), rotary detent `tick` (`sfx/scrubber_tick.wav`), or magnetic `latch` (`sfx/switch_latch.wav`).
- **Layer 3 (Portal Weight / Resolution):** Deep velvet `portal` (`sfx/portal_drop.wav`) on Light→Dark transitions, radiant `bloom` (`sfx/bloom_chime.wav`) on bright resets, and warm `chord` (`sfx/analog_chord.wav`) on the final lockup.

### Declarative `@cue` Directives & Auto-Cuer CLI
Embed semantic `@cue` comments directly inside your scene's `<script>` block right next to animation timestamps:

```javascript
// @cue 0.85 swell volume=0.78
// @cue 2.20 glint volume=0.74
// @cue 3.55 transition volume=0.80
// @cue 7.65 portal volume=0.85
// @cue 9.25 bloom volume=0.82
```

Then generate `cues.json` automatically across every scene:

```bash
python scripts/kinearc_cli.py autocue --project kinearc.project.json --out audio/cues.json
```

`scripts/audio_mix.py` automatically resolves `sfx/*.wav` from `assets/sfx/`, pre-composites cues in 48kHz stereo NumPy with sample-wise soft-knee limiting (unity gain on quiet transients, zero command-line overflow), and auto-ducks BGM when needed.
