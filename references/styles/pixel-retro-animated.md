# Style Profile: Animated Pixel-Art & Sprite-Stacking (`pixel-retro-animated`)

Use this profile for 9:16 or 16:9 tech explainers, dev stories, or real-world topics rendered in crisp, handcrafted animated pixel art (inspired by animated pixel banners and indie retro games) paired with fake-3D rotatable props from the `sprite-stacking` skill.

## Visual Identity
- **Crisp Pixel Grid:** Author artwork on a clean integer pixel grid (e.g. `180x320` or `270x480` logical pixel canvas scaled cleanly by `4x` or `6x` to `1080x1920`) with `image-rendering: pixelated` and integer-snapped coordinates (`Math.round`) so edges never blur.
- **Curated Limited Palette (8-12 colors max):** Lock one cohesive retro palette in `design-manifest.json` (e.g. warm nocturnal slate `#141824` + cream `#f4eedc` + amber `#f5a623` + teal `#2ec4b6`, or warm parchment + charcoal + vermilion). Never use muddy gradients or generic SaaS white drop-shadow cards.
- **Sprite-Stacking 3D Props:** For hero objects, icons, machines, or maps that rotate in 3D space, generate vertical slice strips with the `sprite-stacking` skill and render them deterministically via `window.kinearc.seek(t)`.
- **Dual-Cadence Motion:** Animate pixel sprites and character idle loops at authentic stepped cadence (`8-12 fps` stepped frame index) while keeping camera pans, parallax layers, and match-cut wipes smooth at `60 fps`.
- **Typography & Safe Zones:** Pair a crisp bitmap/pixel display font (e.g. Silkscreen, Press Start 2P, or Pixelify Sans, SIL OFL) for short 2-5 word punchlines with a clean readable geometric mono/sans for body captions inside `9:16` safe zone `x: [72..930]`, `y: [220..1560]`.

## Audio Rule (No Cheap Beep Slop)
- **BGM:** Generate bespoke chiptune-hybrid or lo-fi retro tracks with `kinearc bgm acestep` (`ACE-Step-1.5`), never crude Python sine-wave loops.
- **SFX:** Use real recorded tactile foley from `sonniss-gdc-2026` (mechanical keyboard switches, cartridge clicks, cassette latches, analog dials) or `Stable Audio Open 1.0`, synced directly from scene `EVENTS` / `@cue` timestamps.
