# Style Profile: Animated Pixel-Art & Sprite-Stacking (`pixel-retro-animated`)

Use this profile for 9:16 or 16:9 tech explainers, dev stories, or real-world topics rendered in crisp, handcrafted animated pixel art (inspired by animated pixel banners and indie retro games) paired with fake-3D rotatable props from the `sprite-stacking` skill.

## Visual Identity
- **Pure 2D vs HD-2D 3D Rendering:**
  - *Pure 2D pixel canvas:* Author on an integer pixel grid (`180x320` or `270x480` scaled cleanly by `4x`/`6x` to `1080x1920`) with `image-rendering: pixelated` and integer-snapped coordinates.
  - *HD-2D (2D pixel sprites inside a 3D Three.js world):* **NEVER** render Three.js at low resolution (`270x480`, `antialias: false`) and upscale 4x; diagonal 3D edges will shimmer and jag during camera motion. Render WebGL at full target resolution (`1080x1920`, `antialias: true`, `PCFSoftShadowMap`) while keeping `THREE.NearestFilter` on pixel textures and character sprites.
- **Curated Limited Palette (8-12 colors max):** Lock one cohesive retro palette in `design-manifest.json` (e.g. warm nocturnal slate `#141824` + cream `#f4eedc` + amber `#f5a623` + teal `#2ec4b6`, or warm parchment + charcoal + vermilion). Never use muddy gradients or generic SaaS white drop-shadow cards.
- **Sprite-Stacking 3D Props:** For hero objects, icons, machines, or maps that rotate in 3D space, generate vertical slice strips with the `sprite-stacking` skill and render them deterministically via `window.kinearc.seek(t)`.
- **Multi-Frame Rich Animation & Lip-Sync Talking Portraits (`assets/craft/kinearc-puppet.js` + `kinearc sprite-prep`):**
  - Go all out on sprite variety so scenes feel alive: author **8-12+ full-body poses/frames** per lead character (multi-frame typing, gesturing, leaning, nodding, reacting, walking cycles) plus a **4-mouth-shape lip-sync portrait strip** (`closed`, `half`, `open`, `wide`) + `blink` frame per calm expression (`neutral`, `curious`, `focused`, `amused`, `skeptical`, `concerned`).
  - Drive portrait mouth shapes directly from 60fps `voice_envelope.json` via `evaluateTalkingPortrait(t, { envelope, emotionBeats })` so the speaker's mouth moves naturally with every syllable and blinks periodically while staying grounded (no twitchy vertical bobbing).
  - Always remove chroma backgrounds with edge despill and normalize every pose by **head-centroid X and foot-baseline Y** on a uniform aspect-preserving canvas (`kinearc sprite-prep`). Never stretch poses to fit a box (causes squashing) and never split sheets by blind equal columns when extended arms or props cross column midpoints.
- **Anti-Flicker HD-2D Floors (`assets/craft/kinearc-camera.js`):** Keep `THREE.NearestFilter` on hero 2D character sprites, but use `applyFloorAntiFlicker` (`LinearMipmapLinearFilter` + max anisotropy) on receding 3D floor/wall planes plus `configureCleanShadowLight` (`normalBias: 0.03`) and `preventZFighting` on rugs/posters so floors never flicker during camera moves.
- **2D-in-3D Staging Physics:**
  - Never call `lookAt(camera)` on seated 2D sprites placed between 3D furniture meshes (rotating the sprite plane clips it into sofas/tables). Lock `rotation.y` parallel to the furniture plane and offset slightly toward the camera side of the seat edge (`x_char < x_seat_edge`) so depth-buffer never slices furniture over legs.
  - Gate walk-cycle frames strictly on horizontal velocity (`speed > 0`); switch immediately to standing idle when stopped.
  - When generating seated sprite sheets with AI image tools, explicitly prompt `"invisible seat, NO chair, NO stool, NO bench"` on a solid flat chroma background (`#FF00FF`, or `#00FF00` when the outfit contains pink or purple) rather than trying to paint out baked-in furniture later.
- **Talking Inside the Scene:** The full-body character can speak without a portrait box. Lock the body and hair to one frame and swap only the eye and mouth areas, driven by the voice envelope. Separate AI-drawn frames shift by a few pixels, so align them before copying those areas.
- **Sprite Sheets From an Image Model:** Attach one reference per request and repeat outfit, height and direction in the prompt. Leave props out of the hands so poses stay reusable. After cutting, compare head size across sheets and look for swapped hands or a mirrored hairstyle.
- **Do Not Rig a Finished Sprite:** Cutting a flat sprite into limbs distorts the body. Draw more poses instead. Rebuilding a pixel character in 3D is a project of its own; test the side and three-quarter views before planning an episode around it.
- **Keep Sprite Colors:** Full scene lighting makes a sprite darker than its world. Show it in its own colors with a light tint of the room.
- **Captions and Logo:** Words can sit in the scene without a box if contrast and size hold at 360 px, and the text must match the narration exactly. Print the logo on props such as a carton or notebook instead of a fixed corner.
- **Dual-Cadence Motion:** Animate pixel sprites and character idle loops at authentic stepped cadence (`8-12 fps` stepped frame index) while keeping camera pans, parallax layers, and match-cut wipes smooth at `60 fps`.
- **Typography & Safe Zones:** Bundle local OFL display + readable body fonts (never system `Segoe UI` or raw `monospace`) and keep dialogue legible (`~38-40px` on `1080w`, verified at `360x640` mobile scale) inside `9:16` safe zone `x: [72..930]`, `y: [220..1560]`.

## Audio Rule (No Cheap Beep Slop)
- **BGM:** Generate bespoke chiptune-hybrid or lo-fi retro tracks with `kinearc bgm acestep` (`ACE-Step-1.5`), never crude Python sine-wave loops.
- **SFX:** Use real recorded tactile foley from `sonniss-gdc-2026` (mechanical keyboard switches, cartridge clicks, cassette latches, analog dials) or `Stable Audio Open 1.0`, synced directly from scene `EVENTS` / `@cue` timestamps.
