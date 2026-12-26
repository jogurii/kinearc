# `kinearc` Unified Design System & Anti-AI-Slop Production Rules (v5.0)

This is the single design authority for every video, explainer, promo, or motion graphic produced with `kinearc`. Always pair this guide with **exactly ONE** style profile from `references/styles/` chosen by the user.

---

## 1. The Owner Picks Every Creative Choice (4 Gates)

The list below is written for a narrated video. The table in `references/index.md` shows what each gate holds in the other workflows.

Never generate a full rendered video blindly in one shot. `kinearc` generates **options**; the owner chooses:

1. **Gate 1 — Brief, Storyboard & Style Profile (Before Any Asset or Scene Code):**
   Write three concise markdown source-of-truth files in the project folder:
   - `BRIEF.md` (topic, target audience, duration, aspect ratio `9:16` / `16:9`, pacing profile `human-explainer` / `fast-shorts` / `cinematic`)
   - `STYLE.md` (chosen profile from `references/styles/`, 3-color palette, display/sans/mono fonts, audio key/mood — or measured directly from a user reference video via `extract_full_motion.py`, `measure_shapes_colors.py`, `extract_audio_style.py`)
   - `STORYBOARD.md` (follow the mandatory 12-field **Director Shot Sheet** in `references/director-shot-sheet.md`: beat purpose, clean narration, voice style, set/lighting arc, `kinearc-camera.js` preset + framing, character blocking/action, secondary life/cameo, lip-sync portrait emotion, evidence/FX insert, motivated exit transition, and `"See it -> Hear it"` SFX cues; enforce the No-Repeat Scene & 30-Degree/Scale-Jump rules)
   Wait for user approval before building scenes.

2. **Gate 2 — Style Frames (Before Full Multi-Scene Coding):**
   Render **2–3 hero style frame options** (1 still PNG each via `kinearc stills`, NOT a full video) so the owner picks the exact look, typography weight, and color polarity.

3. **Gate 3 — Interactive Audio Audition (Before Final Mix):**
   Generate an interactive audition board (`kinearc media sfx-audition <folder>` or `kinearc sfx board`) with loudness-matched takes for **Voice**, **BGM**, and **SFX**. Let the owner mark `Keep / Maybe / No` and copy their picks JSON. Never sneak unapproved sounds or silent placeholders into the final video.

4. **Gate 4 — Final Review Board (Before Calling It Done):**
   Show the owner one page with, per scene: the approved style frame next to the matching frame of the final render (same timestamp), every difference named with its reason, a checks table (`audit` result, `ffprobe` streams, LUFS / true peak, safe-zone check) and a short "not done or not verified" list (e.g. not watched on a phone, captions not checked by a native speaker). Look at every frame on the page yourself before sending it.

### Match the gates to the job
Gates protect choices the owner has not made yet. Run the ones the job needs:

| Job | Gates |
| :--- | :--- |
| New video, or a new look for an existing one | All four |
| New version of an approved video (translation, recut, other aspect ratio) | Reuse the locked picks. Reopen only the gate whose layer changes (new voice: Gate 3), then Gate 4 |
| Fix or small revision the owner described | None. Make the change, render the affected moments before and after, and report |
| Test shot, engine check or experiment | None. Say in one line what you will build, then show the result and mark it as a test |

- If the owner says to choose for them, take the recommended option, record it as your ruling in `progress.md`, and keep going to the next gate they still want.
- Between gates, finish the work without stopping for reversible details. Mention those in the report.
- Always ask before spending money, publishing, cloning someone's voice, or overwriting an approved master.

### How the gates run smoothly
- **Recommend on every question.** Each option set marks one "Recommended" with a one-line why that includes how it fits the picks already made. The owner still chooses.
- **One question per layer, then mix.** Split a look into layers (type, palette, motion speed, background) and show a live "your mix so far" row instead of one big combined option.
- **Never ask twice.** Write each pick with its date into the project's `progress.md` (or `STYLE.md`) and read it before the next board; a picked value shows as "(your pick)".
- **Picks survive a broken page.** Every board has a "My picks" box with a Copy button (clipboard API, then `execCommand('copy')`, then select + "press Ctrl+C") and keeps picks in `localStorage`; the owner pastes the line in chat if saving fails.
- **Serve boards over http** (`python -m http.server`), not `file://`: in-app browsers may show a static snapshot without media.
- **Say speeds and sizes plainly** (px/s, seconds, frame step) and show options live side by side at real speed; labelled A/B clips confuse.
- **Keep one active board.** Move reviewed boards to `archive/` once their picks are recorded.

## 1b. Long Projects, Handoff and Repeated Mistakes
- Keep `progress.md` in the project: every pick and every judgment call (`Ruling: what — why — cost if wrong`).
- Before a long pause or a switch to another AI/model: save a checkpoint folder (project file, `progress.md`, `BRIEF/STYLE/STORYBOARD`, renders list, README with how to resume) and write a short handoff note (what changed, what is next, open questions).
- A mistake that happens a second time becomes an automatic check (a test, an `audit` rule or a script), not only a note.
- Do fresh trend research (`references/trend-research.md`) before design decisions, not from memory.

---

## 2. Asset Sourcing Ladder (How We Kill AI Slop)

Code is for **layout, editorial typography, SVG charts/routes/callouts, UI chrome, camera choreography, and smooth transitions** — NEVER for drawing complex characters, vehicles, animals, or products out of primitive `ctx.arc` circles or raw Blender spheres.

Go down this ladder and stop at the first rung that yields an authentic, cohesive asset:

| Rung | Asset Type | Tools & Workflow |
| :--- | :--- | :--- |
| **1. Real / Curated** | User talking-head video, real screen recordings, real voice recordings, authentic SVG brand logos/icons, CC0 illustrations, Sonniss GDC foley | `kinearc face prepare`, `kinearc sfx library ... auto`, user-provided files |
| **2. Generated Visual / 3D Asset + Clean Prep** | 2D editorial illustrations / character poses (idle, talk, blink) cleaned of background fringe; or real `.glb` 3D props | `kinearc media cutout in.png out.png --outline 0 --no-shadow` (CIE Lab flood-fill + edge despill); `kinearc asset3d from-image` / Blender real `.glb` |
| **3. HTML/CSS + SVG Motion Kit** | Typography, Neo-Brutalist/macOS UI cards, animated SVG charts (`mountChartSVG`), SVG callout leader lines (`mountCalloutSVG`), cartographic routes, real-asset puppet lip-sync (`mountPuppetLayer`), captions (`mountCaptionBar`) | `assets/craft/kinearc-stage-dom.js` + `engine/render.mjs` (Chromium subpixel rendering) |

> **Hard Ban List:** No glowing neon purple/cyan dark-mode slop, no fake fabricated SaaS dashboards, no chunky stacked dark pill boxes around captions (`karaoke-pill`), no primitive circle-and-rectangle characters when real SVG/PNG cutouts can be used, no generic Windows `Segoe UI` fallback when editorial font stacks are available.

---

## 3. Editorial Typography, Whitespace & Pacing

- **Typography Hierarchy:** Pair an editorial serif or geometric display face (`Instrument Serif` / `Plus Jakarta Sans`) with a technical monospace (`JetBrains Mono`) for data labels.
- **Safe Zones (`9:16` 1080×1920):** Keep all essential text, callouts, and captions strictly inside `x: [72..930]`, `y: [220..1560]`. Preview platform overlays (`HUD: TikTok / Reels / Shorts`) in `kinearc ui`.
- **Frame Fill by Beat Type:** Decide what each beat is for, then use its row. This table is the only source for fill and open-space numbers:

  | Beat type | Fill | Interface elements |
  | :--- | :--- | :--- |
  | Kinetic type (promo, showreel, punch line) | 1-3 words across 70-85% of the frame width | None |
  | Product or object hero | One subject, 60-75% of the frame open | None, or one short callout |
  | Explainer, UI or data | One idea, 35-40% of the frame open around it | Windows, cards and charts that carry the explanation |
  | Minimalist concept | One small motif, 85-95% open | None |
  | Full-bleed footage or 3D | Edge to edge, with a calm area behind any text | Captions only |

  Alternate beat types across a video so the scale changes. Decorative chrome (fake timecodes, corner tags, status pills, footer notes) stays out of every row. If the viewer learns nothing from an element, remove it.
- **Human Pacing (Default for Explainers):**
  - Calm conversational speech: Edge `rate: "-1%"` with `beat_gap: 0.34–0.42s`.
  - Give each scene **5.5–9.0 seconds** and build it from 1–3 shots. Shot lengths and the limits the audit checks are in the pacing table in `references/director-shot-sheet.md`. Cut hard between shots of one scene, and use **`0.55–0.65s`** transitions (`sceneProgress`) between scenes that change place or topic.
  - Run mode-aware QA: `kinearc audit --timeline timeline.json --profile human-explainer` (or `--profile fast-shorts` / `cinematic`).

---

## 4. Coherent Audio Craft (All Workflows)

Follow the **Audio Ladder** in `references/sourcing.md` so voice, music, and effects share one world and never fight for the same frequencies:

- **One Family, One Key:** Define the sonic palette before picking sounds (e.g. warm acoustic/marimba + tactile paper/UI clicks, or VST3 harmonic cues locked to the active chord progression). Log source & licence per file in `audio/credits.json`.
- **Voice is Hero (Narrated & Footage):** Target `-14 LUFS` (`voice_polish: true`, `loudnorm: true`). Support optional multi-mood voice cloning (`kinearc voice profile save` + `add-mood` → `profile:<name>:<mood>` per beat).
- **Clean Music Beds:** For custom beat-locked tracks, render VST3 stems (`Surge XT` + `pedalboard`) blended with audited dry one-shots (`references/song-from-reference.md`, section 3b). For AI BGM beds, follow the **2-3 instrument rule** (1 melody + 1 steady bed + optional soft pulse) and loop on bar lines (`kinearc media sfx-loop`).
- **3-Band Carved SFX Mix:** Build and balance effects with `references/sound-effects.md` (`kinearc sfx-balance`, which preserves `<280 Hz` bass while carving `280-3500 Hz` for SFX or speech) and finish at `-1.0 dBFS` true peak. Audition takes on a board before locking the final mix.
