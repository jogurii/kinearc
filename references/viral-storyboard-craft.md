# Viral Short-Form Storyboard & Living Multi-Scene Explainer Playbook

Use this playbook **before** authoring any `storyboard.json` or Blender/WebGL explainer short for TikTok, YouTube Shorts, or Instagram Reels.

> **Style Separation Rule:**
> - For **Portfolio / Branding / Typography Motion Graphics**, use `references/master-motion-design-craft.md` (Tohid Golkar editorial minimalism & chiaroscuro).
> - For **Science / Story / Educational Explainers**, ALWAYS use **this playbook** — approachable, living, multi-scene visual storytelling with an active narrator, tactile stylized lighting, and real-world scene transitions.

---

## 1. Living Multi-Scene Explainer Rules (Mandatory — Zero Monotonous Single-Object Black Voids)

1. **Literal Visual Progression & Scene Transitions:** NEVER orbit one static object in an empty black void for 25 seconds. Every beat MUST build the literal environment described by the narration and transition organically into the next:
   - Mention a **truck on a road** → show an actual stylized truck driving past lane lines & trees, then **dive the camera through the container wall** into the interior mechanism.
   - Mention **outer space vs freezing cold** → transition into a physical split diorama comparing frost/thermometer against stars & miniature Earth.
   - Mention **traveling from Switzerland to Germany** → crane up into a 3D relief map diorama with an animated route arc & miniature vehicle.
   - Mention a **mosquito wing vs explosion** → show an actual stylized miniature mosquito next to a tiny harmless sparkle puff, then bloom into a rotating galaxy.
2. **Light, Tactile Stylized Aesthetic (The Viral Sweet Spot):** Avoid both extremes — never too flat/boring 2D boxes, and never overly dark/hyper-realistic cold renders. Target **Stylized Matte-Clay / Tactile Diorama Lighting** (soft warm Nordic daylight, clean sky gradients, matte ceramic/clay & satin metal materials, soft shadows, friendly approachable color harmony).
3. **Active Character Narrator in the Story:** Include a consistent **3D matte-clay or expressive 2D narrator character** driven by deterministic 60fps `voice_envelope.json` lip-sync (`amp` + `viseme`), blinking, eyebrow acting, and pointing gestures reacting to each beat's events (excitement, surprise, relief, knowing smile).
4. **Rich, Detailed `scene_prompt` per Beat:** Never write a 5-word prompt. Every beat in `storyboard.json` must specify: **environment/backdrop, lighting & palette, primary physical action, narrator expression/gesture, and exact camera transition into the next beat**.
5. **Minimal On-Screen Text (Zero Pill Slop):** Let the visuals and narrator hold attention. Use clean floating `editorial-clean` captions (zero dark pill boxes), `show_header: false` on story-driven pieces, and leave >= 50% of beats with `overlays: []` (only add a whisper-clean map pin or single key number where genuinely helpful).
6. **Moment-Matched Bespoke Local AI Audio (Mandatory):**
   - **Music (BGM):** Generate original instrumental music matched to the topic's mood/tempo using installed **ACE-Step-1.5** (`kinearc bgm ai --backend acestep --prompt "..." --bpm ...`) — not generic synth beeps.
   - **SFX Foley:** Source real tactile foley from `E:\RobloxForge_AI\libraries\sonniss-gdc-2026` (`kinearc sfx library search auto ...`) and/or bespoke **Stable Audio Open 1.0** (`kinearc sfx batch --mode tier2`) synced to every physical action (truck pass-by, pneumatic hiss, magnetic hum, suspension 2G thud, map whoosh, mosquito buzz, cosmic swell).
7. **Seamless Loop-Back Ending:** Write the final line so it flows naturally back into Beat 1, boosting completion rate.

---

## 2. Choose One of 8 Distinct Visual Archetypes (Never Repeat the Same Look Twice in a Row)

Rotate across these 8 visual directions so your channel feels hand-directed:

| # | Archetype | Theme Token | Visual Storytelling Technique | Best Topics |
| :--- | :--- | :--- | :--- | :--- |
| **1** | **Mechanical / Medical Cutaway** (*Zack D. Films*) | `clean-cinema` or `tech-blueprint` | Blender 3D cross-section, moving internal parts, physical snap/clamp + sparse 3D-anchored callouts | How things work, anatomy, engineering, aviation |
| **2** | **Noir Case-Study / Mystery** | `noir-documentary` | High-contrast dark lighting, slow dolly-in, `zoom_reticle` spotlighting one clue, quiet tension riser | True tech mysteries, historical failures, cyber stories |
| **3** | **Editorial Explainer** (*Vox* style) | `editorial-vox` | Warm bold yellow highlights, `split_compare` cards, sticker cutouts (`media cutout`), clean graph sweeps | Economics, psychology, urban design, culture |
| **4** | **Scale & Perspective Zoom** | `clean-cinema` | Continuous camera pullback comparing micro → human → building → planet sizes | Space, deep sea, megastructures, biology |
| **5** | **Mythbuster Versus** | `editorial-vox` | Split-screen `split_compare` (Myth vs Reality), red X shatter → emerald proof reveal | Everyday misconceptions, health & physics myths |
| **6** | **Live Gauge / Stress-Test Sim** | `tech-blueprint` | 3D object under pressure + animated `gauge_meter` rising toward failure threshold + sudden snap | Material strength, deep-sea pressure, speed records |
| **7** | **Step-by-Step Chain Reaction** | `tech-blueprint` | 3–4 rapid domino beats (`1.8s` each) where Beat N's action triggers Beat N+1's SFX & motion | Domino failures, chemical/electronic chains |
| **8** | **Pure Kinetic Infographic** (Archetype A) | `tech-blueprint` / `editorial-vox` | Zero Blender wait (~60s render); crisp WebGL2 `.glb` turntable + animated counters & blueprint grids | Finance, AI benchmarks, software/product explainers |

---

## 3. Six Proven 0–2.5s Hook Formulas

Every Beat 1 MUST trigger curiosity inside the first **1.5–2.5 seconds** (<= 11 words):

1. **Impossible What-If:** *"What happens if every elevator cable snaps at once?"* / *"Gimana kalau semua kabel lift putus barengan?"*
2. **Hidden Detail Reveal:** *"Look closely at this tiny hole on airplane windows—it saves your life."*
3. **Counter-Intuitive Reversal:** *"The safest seat on a roller coaster isn't where you think."*
4. **Instant Consequence First:** Start *in media res* on the impact/failure frame, freeze for 0.4s, then rewind: *"Here's why this steel beam snapped in 0.2 seconds."*
5. **Scale Shock:** *"If Earth were a marble, the Sun would be wider than your bedroom."*
6. **Personal Stakes:** *"Your phone battery is silently doing this every night at 100%."*

---

## 4. Audio-First Craft Checklist (Zero Flat Audio)

- Mark **1–2 power words per beat** with `*asterisks*` so kinetic captions emphasize only the emotional/factual anchor—never highlight every word.
- Pair every visual state change with **original layered or Tier-2 Stable Audio Open SFX** (`kinearc sfx batch` / `kinearc sfx layer`), not generic repetitive beeps.
- Use **micro-silence (0.15–0.25s beat drop)** right *before* the twist/impact word so the following metallic clamp / sub-drop hits 3× harder.
- Always finish through `kinearc audio mix --loudnorm` (`-14 LUFS`, sidechain-ducked BGM under narration).

---

## 5. Declarative `storyboard.json` Schema for Universal Overlay (`kinearc-overlay-engine.js`)

AI agents only need to author a compact `storyboard.json` (~45 lines) — zero repetitive HTML boilerplate:

```json
{
  "title": "Kenapa Jendela Pesawat Punya Lubang Kecil?",
  "theme": "noir-documentary",
  "voice": "id-male",
  "beats": [
    {
      "id": "hook",
      "tag": "RAHASIA KABIN",
      "narration": "Pernah lihat *lubang* kecil ini di jendela pesawat?",
      "overlays": []
    },
    {
      "id": "pressure",
      "tag": "TEKANAN 10 KM",
      "narration": "Di ketinggian sepuluh kilometer, tekanan udara bisa *memecahkan* kaca biasa.",
      "overlays": [
        { "type": "gauge_meter", "label": "TEKANAN KABIN", "from": 0.2, "to": 0.94, "max": 8, "unit": " PSI", "y": 470 },
        { "type": "zoom_reticle", "anchor": "bleed_hole", "radius": 84 }
      ]
    },
    {
      "id": "proof",
      "tag": "KATUP PENYEIMBANG",
      "narration": "Lubang ini *menyeimbangkan* tekanan antar lapisan kaca agar tetap *aman*.",
      "overlays": [
        { "type": "anchor_callout", "anchor": "bleed_hole", "label": "BREATHER HOLE", "label_y": 700 },
        { "type": "split_compare", "left_title": "TANPA LUBANG", "left_value": "RETAK", "right_title": "DENGAN LUBANG", "right_value": "AMAN", "y": 480 }
      ]
    }
  ]
}
```
