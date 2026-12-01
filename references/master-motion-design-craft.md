# Master Motion Design Craft (Editorial & Conceptual Art Direction)

Distilled from senior multidisciplinary art direction (studied directly from Tohid Golkar's `@tohidgolkar` reels, `Wordography` series, geometric posters, and dual-polarity editorial systems) so `kinearc` outputs feel **hand-crafted by a seasoned human designer** rather than generic AI video templates.

---

## 1. The Anti-Pill Rule (Zero AI-Slop Chrome)

Generic AI short-form editors wrap every subtitle, header, callout, and KPI inside dark rounded pill boxes (`border-radius: 20px`) with neon strokes. Viewers subconsciously classify pill-heavy layouts as automated slop within 0.5 seconds.

**Default `kinearc` rule:**
- **Captions:** Use `caption_style: "editorial-clean"`, `"wordography-bold"`, or `"minimal-cinema"` (floating typography with layered optical drop shadow, generous proportional word spacing, and razor-thin emphasis underlines — **no pill boxes**). Never use `"karaoke-pill"` unless a client explicitly requests it.
- **Chapter headers:** A `2px` retention hairline + tiny geometric square marker + clean uppercase eyebrow — no rounded header badge.
- **Callouts:** A `2px` architectural leader line + floating text + precision underline rule — no floating dark badge.
- **KPI / Comparisons:** Open-corner architectural brackets (`TO/GO` square-in-square motif) or a single `2px` central vertical hairline divider — no heavy card borders.

---

## 2. Surgical Conceptual Restraint ("One Visual Punchline Per Beat")

From the *Wordography* discipline (`SHARP`, `invisible`, `HEADPHONE`, `Giraffe`, `win`, `Balance`, `Before/After`):
- **One idea per visual beat.** Never dump 3 icons, 2 stat cards, and a progress gauge on top of a 3D scene simultaneously.
- **Turn typography into the visual metaphor.** Use the `wordography_title` overlay module when introducing a concept:
  - `variant: "bracket"` — crisp 90-degree open-corner brackets framing a bold hero word (`TO/GO` architectural discipline).
  - `variant: "split"` — stark weight polarity (`200` ultra-light left half vs `900` heavy accent right half) for contrast/before-after concepts.
  - `variant: "elevate"` — single letter lifted onto a visual podium (like `win`) for hierarchy/victory beats.
  - `variant: "invisible"` — selective glyph fade for hidden/missing/invisible concepts.
- **Let strong 3D or character beats breathe.** At least 25% of beats in any short should have `overlays: []` so the viewer's eye rests on the subject, motion, and audio.

---

## 3. Weight Contrast Over Font Mixing

Professional editorial systems rarely mix 3–4 novelty fonts. Instead:
- Stick to **one clean geometric sans-serif family** per video (or pair one geometric sans with one editorial serif strictly inside `paper_highlight` archive clippings).
- Create unmistakable hierarchy through **extreme weight & scale contrast**:
  - Eyebrows, labels, metadata: `200`–`300` light weight, uppercase, generous tracking.
  - Focal numbers, hero words, emphasis captions: `800`–`900` heavy weight, tight optical framing.

---

## 4. Dual-Polarity Gallery Color Discipline

Choose one intentional visual polarity per episode (never random rainbow gradients):

| Theme ID | Polarity | Background | Ink / Text | Accent Discipline | Best For |
|---|---|---|---|---|---|
| `tohid-editorial` | Dark Chiaroscuro | True black `#000000` | Crisp white `#FFFFFF` | Single atmospheric accent: Terracotta `#9E2F20` or Deep Teal `#105A80` | 3D cutaway explainers, design breakdowns, tech/psychology essays |
| `tohid-gallery` | Light Gallery | Warm gallery `#EFEFEF` / `#FFFFFF` | Charcoal `#111111` | Single editorial accent `#9E2F20`; color lives ONLY inside the hero prop/character | Wordography reels, ink stick-figure explainers, minimal visual essays |
| `noir-documentary` | Cinema Dark | Deep obsidian `#06070A` | White `#FFFFFF` | Cool slate `#E2E8F0` + surgical crimson `#EF4444` alert | Mystery, engineering failures, historical investigations |
| `clean-cinema` | Open Film | Transparent over 3D/footage | White `#FFFFFF` | Whisper-quiet `minimal-cinema` subtitles, minimal scrim | Pure Blender 3D / cinematic storytelling |

**Chiaroscuro rule:** When placing a 3D model, cutout, or halftone host on a dark background, let shadows merge smoothly into `#000000` (no harsh white cutout halo or fake neon outer glow).

---

## 5. Architectural Composition & Negative Space

- Keep **at least 40% of the 9:16 canvas open** (intentional negative space).
- Respect the exact social safe zone `x: [72..930]`, `y: [220..1560]` — verify with the **TikTok / Reels / Shorts HUD** toggle in `kinearc ui` and run `kinearc audit --timeline timeline.json` before rendering final video.
- Use **camera physics** (`blender_camera_fx.py` in 3D, `kinearc-camera-fx.js` in 2D) with subtle handheld breathing (`0.18–0.28`) and damped impact recoil on key spoken moments so motion feels physically weighted rather than linearly keyframed.

---

## 6. High-Craft Storyboard Module Recipe

```json
{
  "theme": "tohid-editorial",
  "caption_style": "wordography-bold",
  "voice_polish": true,
  "auto_word_sfx": true,
  "camera_fx": { "enabled": true, "handheld": 0.22, "impact_strength": 6 },
  "beats": [
    {
      "id": "hook",
      "tag": "01 / HOOK",
      "overlays": [
        { "type": "comment_hook", "author": "@arif.tech", "text": "Wait... why don't elevators ever fall?", "y": 410 }
      ]
    },
    {
      "id": "proof",
      "tag": "02 / CONCEPT",
      "overlays": [
        { "type": "wordography_title", "text": "FAILSAFE", "eyebrow": "OTIS 1852", "variant": "split", "y": 500 }
      ]
    },
    {
      "id": "archive",
      "tag": "03 / EVIDENCE",
      "overlays": [
        { "type": "paper_highlight", "source": "ENGINEERING RECORD", "text": "Each cable holds 100% of the full cab load.", "highlight": "100% of the full cab", "y": 510 }
      ]
    },
    {
      "id": "inspect",
      "tag": "04 / MECHANISM",
      "overlays": [
        { "type": "xray_loupe", "anchor": "brake_clamp", "label": "WEDGE LOCK", "radius": 108 }
      ]
    }
  ]
}
```
