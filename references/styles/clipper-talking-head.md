# Style Profile: Talking-Head Clipper (`clipper-talking-head`)

**Best for:** Podcast highlights, founder commentary, direct-to-camera teaching, and opinion clips where the human speaker carries 90% of the attention.

## Visual DNA
- **Base Footage:** Real speaker video cropped cleanly to `9:16` via `kinearc face prepare --video raw.mp4 --out-dir proj --min-silence 0.72` (removes long dead air while preserving natural human breaths).
- **Minimal Editorial Overlays:**
  - Opening `2.5–3.0s` bold white drop-shadow hook headline (`y = 330`), zero chunky yellow bar unless explicitly requested by the owner.
  - Clean floating `editorial-clean` captions (`y = 1440`, `54–58px`, crisp optical drop shadow, zero dark pill boxes).
  - Sparse, clean cutout PNG visual props (`kinearc media cutout`) or light contextual B-roll cards only on key punchlines.

## Pacing & Audio
- **Pacing Profile:** Natural speaker cadence; never over-chop into frantic jump-cuts.
- **Audio:** Speaker voice polished (`voice_polish: true`, `-14 LUFS`), very subtle ambient BGM bed (`bgm_vol: 0.12–0.15`, sidechain-ducked), sparse soft UI pops on B-roll card entry (`sfx_duck: true`, `0.15–0.20`).
