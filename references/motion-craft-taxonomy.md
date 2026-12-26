# Motion Graphics Craft Taxonomy & Anti-Slop Pacing Laws

Distilled from frame-by-frame CV and visual analysis of human-crafted motion graphics, kinetic typography reels, and minimalist conceptual shorts. Use this guide alongside `references/anti-ai-slop.md` and `references/design-system.md` to eliminate rushed pacing, rigid typography, and generic slogans.

---

## 1. The 40 / 40 / 20 Motion-Energy Law (Why AI Reels Feel Rushed)

AI-generated motion graphics fail when every beat moves at constant frantic speed trying to hit every drumbeat. Frame-by-frame inter-frame MAE analysis of high-craft human reels reveals a strict energy budget:

| Reel Archetype | Hold / Settle Frames (`MAE < 2.5`) | Smooth Readable Motion (`2.5–12`) | Fast Transition Bursts (`> 12`) | Anchor Shot Duration |
| :--- | :--- | :--- | :--- | :--- |
| **High-Energy Kinetic / Showreel** | **38–42%** | **37–40%** | **20–23%** | **4.5–6.2 s** (with 0.3–0.8 s punctuation cuts) |
| **Minimalist Conceptual / Editorial** | **85–93%** | **5–12%** | **1.5–3%** | **2.5–5.1 s** |

**Rule:** Never chain 10+ consecutive fast cuts at uniform 0.5–1.0 s intervals. Every high-energy sequence MUST be anchored by deliberate hold/settle frames (~40% of total runtime) and at least one 3–5 s breathing shot so the viewer's eye can register craft before the next impact.

These shot lengths are measurements of showreels and concept films. Audit those with `--profile cinematic` and give a run of punctuation cuts one `scene_id`. Explainers and shorts use the pacing table in `references/director-shot-sheet.md`.

---

## 2. Frame-by-Frame Transition Recipes (Zero Generic Fades)

Never default to linear cross-fades or uniform slide wipes. Use these frame-accurate human transition mechanics:

1. **Impact-Frame Shock Cut (3–4 frames @ 30fps / 6–8 frames @ 60fps):**
   - `f+0`: Hard cut to stark high-contrast monochrome silhouette (black on pure white).
   - `f+2`: **1–2 frames** of saturated accent flood (e.g., pure vermilion/red `#e50000`) over the silhouette.
   - `f+3`: **1 frame** of inverted white-on-black silhouette (optional razor-thin diagonal white slash).
   - `f+4`: Snap into full-color shaded 3D or vibrant hero frame.
   - *Use for:* Climax drops and high-impact reveals where physical shock is needed.

2. **Polarity-Invert Type Warp Cut (1-frame hard flip):**
   - Animate display typography with **non-rigid mesh/wave deformation** (arch warp, center pinch, outer letter bulge — never static rigid boxes) on pure black.
   - On the cut frame (`f+0`), **hard-invert polarity** (white-on-black -> black-on-white) while keeping the new word **continuously bulging/breathing** across `f+0..f+12` before snapping into the next scene.

3. **Single-Motif Continuous Object Morph (Minimalist Conceptual):**
   - Carry **one tiny geometric anchor** across the entire film (e.g., a punctuation mark, dot, or line occupying `< 10%` of the frame on `85–95%` open negative space).
   - Morph it logically from object to object (`dot -> horizontal lines -> isometric stack -> spinning disc -> tilted vessel -> falling drop -> outline icon -> full-bleed 3D repeating grid`).
   - Hold each resolved form for `1.5–3.0 s` before initiating the next morph.

4. **Physics-Driven UI & Token Drop:**
   - Instead of fading in text bullets, drop tactile rounded pills/tokens under real 2D gravity with collision stacking onto a subtle transparency checkerboard or clean paper ground, or tilt real product UI panels in 3D perspective with depth-of-field motion.

---

## 3. Polarity & Visual Rhythm Architecture

High-craft reels avoid staying dark-on-dark for the entire duration. Measured luminance polarity budgets:
- **Editorial / Showreel:** ~39% Dark (`luma < 0.35`), ~44% Bright/Paper-White (`luma > 0.65`), ~17% Midtone/Color.
- **Minimalist Conceptual:** ~67% Bright/Paper-White, ~26% Stark Black punctuation, ~7% Midtone.
- **Abstract 3D / Iridescent:** ~39% Deep Black void, ~50% Vivid Midtone gradients (cyan/coral/chrome), ~11% Bright specular flash.

---

## 4. Copywriting Anti-Slop Law (Ban Generic Tech Slogans)

Generic AI promo copy (`PURE MATH`, `REAL LIGHT`, `REAL PHYSICS`, `NEXT-GEN ENGINE`, `ONE ENGINE. ANY MEDIUM.`) immediately signals AI slop, no matter how good the shaders look.

- **Use micro-storytelling or concrete truth:**
  - *Bad (generic AI):* `PURE MATH` / `REAL LIGHT` / `EVERY FRAME DETERMINISTIC`
  - *Good (human, concrete, memorable):* A short narrative arc with human voice (e.g., `No timeline.` -> `No keyframes.` -> `Just one function.` -> `seek(t)` -> `This entire film is 100% code.`) OR concrete visual proof (showing a single code expression physically mutating into a live 3D/2D world).
- **One idea per hold:** Give every written line at least `1.4–2.5 s` of calm readable settle after entrance — never rush copy just to chase a 120 BPM drumbeat.

---

## 5. One Hero Through the Whole Piece

For music-led pieces without narration, a single object can connect every shot. Give it a job in each one, change its size often, and start each shot where the last one left it. Everything it touches should react. Five ready transformations: `references/hero-morphs.md`. Method, checks and mistakes to avoid: `references/reference-to-original.md`.
