# Style Profile: Illustrated Explainer & Cutout Puppet (`illustrated-explainer`)

**Best for:** Science, history, psychology, and viral "how it works" stories with a recurring illustrated narrator or visual metaphors.

## Visual DNA
- **Assets First (No Primitive Circle Characters!):** Source or generate cohesive 2D editorial illustrations (consistent line weight & color palette) for the hero host (`idle.png`, `talk.png`, `blink.png`) and key scene props.
- **Clean Cutout Prep:** Run `kinearc media cutout raw.png clean.png --outline 0 --no-shadow` (CIE Lab flood-fill + edge despill) — or `--outline 8 --outline-color "#ffffff"` for tactile sticker aesthetics.
- **Animation Engine:** Mount illustrations with `mountPuppetLayer()` in `assets/craft/kinearc-stage-dom.js` for deterministic 60fps breathing, vocal energy lift, natural blinks, and lip-sync frame swaps from `audio/voice_envelope.json`. Pair with subtle multi-layer parallax backgrounds and `mountCaptionBar()` anti-pill captions.

## Pacing & Audio
- **Pacing Profile:** `human-explainer` (`45–90s` runtime, `6–9s` per scene, smooth `0.60s` zoom-dive or glide transitions).
- **Voice:** Personal F5-TTS multi-mood clone (`profile:<name>:<mood>` with `speed: 0.93`) or calm conversational Edge (`rate: "-1%"`).
- **Sound Palette:** Warm acoustic/kalimba/synth ACE-Step score (`90–108 BPM`, 2–3 instruments) + physically realistic scene foley from Sonniss GDC (`sfx_duck: true`, `0.18–0.25`).
