# Style Profile: Hybrid Talking-Head + Coded Motion (`hybrid-face-coded`)

**Best for:** Technical explainers, coding/AI breakdowns, and creator storytelling that alternates between real face-to-camera authority and crisp coded diagrams/UI animations.

## Visual DNA
- **Base + Overlay Architecture:** Prepare real talking-head footage via `kinearc face prepare`, then compose via `kinearc face compose --mode hybrid --cards cards.json` so `engine/render.mjs` composites transparent 60fps HTML/SVG overlays directly over the video plate.
- **Two Cutaway Tiers:**
  1. **Floating Coded Window (`fullscreen: false`):** Compact Neo-Brutalist macOS/terminal/diagram card animating cleanly above the speaker (`y: 280..680`) while the speaker stays visible below.
  2. **Full-Screen Editorial Cutaway (`fullscreen: true`):** Smooth `0.35s` crossfade to a full drafting-paper or dark-blueprint HTML/SVG explanation (charts, code flow, architecture) before returning smoothly to the speaker.

## Pacing & Audio
- **Pacing Profile:** `human-explainer` — switch between face and coded cutaway every `6–10s` on topic transitions so both feel purposeful.
- **Audio:** Speaker microphone hero (`voice_polish: true`), subtle lo-fi/electronic ACE-Step bed (`bgm_vol: 0.14`), crisp dry UI/switch clicks synced to window entries (`sfx_duck: true`, `0.16–0.22`).
