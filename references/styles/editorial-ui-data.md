# Style Profile: Editorial UI & Data Story (`editorial-ui-data`)

**Best for:** Tech breakdowns, finance/business stories, SaaS explainers, news & analytical data stories (inspired by clean Swiss/Neo-Brutalist motion editors).

## Visual DNA
- **Surface Polarity:** Warm architectural drafting paper (`#F6F2EA`, fine 48px grid) alternating cleanly with deep slate (`#0E1117`) for contrast beats.
- **Typography:** `Plus Jakarta Sans` (800/900 headlines, 500 body) + `JetBrains Mono` (timestamps, telemetry, indices) rendered via DOM/SVG (`kinearc-stage-dom.js`), NEVER raw Canvas fallback fonts.
- **Components:** Clean macOS/editorial window frames (`ka-card`), animated SVG line/bar charts (`mountChartSVG`), SVG leader-line callouts (`mountCalloutSVG`), stamped verification badges (`drawEditorialStamp`). Zero neon glow, zero fake SaaS metrics, zero caption pill boxes (`editorial-clean`).

## Pacing & Audio
- **Pacing Profile:** `human-explainer` (`5.5–8.5s` per scene, `0.60s` cubic slide/crossfade, `rate: "-1%"`, `beat_gap: 0.36s`).
- **Sound Palette:** Minimal marimba/rhodes ACE-Step bed (`95–108 BPM`, 2–3 instruments, `bgm_vol: 0.17`) + dry tactile paper turns, vintage analog UI clicks, and crisp mechanical latches (`sfx_duck: true`, cue vol `0.16–0.24`).
