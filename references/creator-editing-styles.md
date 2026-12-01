# Creator Editing Styles, Human Pacing & Voice-First Audio Hierarchy (`kinearc` v4.3)

This guide defines the **3 short-form creator editing modes** built into `kinearc`, grounded in direct visual analysis of top-performing viral TikTok/Reels/Shorts explainers, talking-head clippers, and hybrid tech creators — paired with strict rules for **natural human pacing** and **voice-first sound design**.

---

## 1. The 3 Creator Production Modes

Choose the mode that matches the input footage and creative goal **before** writing code or generating assets:

| Mode | Visual DNA & Inspiration | Best Engine in `kinearc` | When to Use |
| :--- | :--- | :--- | :--- |
| **Mode 1: `coded-2d-explainer`** | Warm architectural graph paper (`#F5F1E8`) or deep blueprint slate (`#0F1420`), Neo-Brutalist macOS UI cards, clean 2D editorial vector diagrams, and a charming lip-synced 2D host (`@dmvtkn`, `@beyondpromptt`, `@celotechan` craft — elevated to editorial agency polish). | **100% Coded HTML/Canvas 60fps** via `assets/craft/kinearc-explainer2d.js` + `assets/craft/kinearc-captions.js` + `engine/render.mjs` | Science, tech, finance, or explainer stories without camera footage. **Never** use crude procedural Blender primitive spheres/cylinders for characters or vehicles. |
| **Mode 2: `clipper-face`** | Real talking-head camera footage (`9:16` crop), natural breath-preserving pause trimming, crisp drop-shadow editorial captions (`editorial-clean`, zero heavy pill boxes), and light contextual B-roll/callout cards (`@raymondchins`, `@theresalearns`). | `kinearc face prepare` + `kinearc face compose --mode clipper` + `engine/render.mjs` transparent overlay | Podcast clips, founder commentary, direct-to-camera teaching, and opinion shorts. |
| **Mode 3: `hybrid-face-coded`** | Real talking-head footage combined with floating Neo-Brutalist macOS code/UI windows and timed full-screen coded 2D diagram cutaways (`@kemal.hibatullah`). | `kinearc face prepare` + `kinearc face compose --mode hybrid --cards cards.json` + `engine/render.mjs` | Technical explainers, tutorials, and storytelling where the creator appears on camera AND illustrates concepts visually. |

> **When to use 3D / Blender:** Only when photorealistic product cutaways, real imported `.glb` CAD/AI models, or physical light simulations genuinely elevate the shot — never as primitive placeholder geometry when 2D editorial vector illustration is cleaner, warmer, and 10x faster to iterate.

---

## 2. Human Pacing & Anti-Rush Rules

Fast, breathless 20-second sprints with 2-second cuts feel robotic and tiring. Real high-retention explainers (`@beyondpromptt`, `@celotechan`, `@so.thats.how`) run **40–95 seconds** with calm, conversational rhythm:

1. **Voice Speed & Delivery:**
   - **Edge TTS:** Use `rate: "-2%"` to `"+0%"` (NEVER `+8%` or faster!).
   - **F5-TTS Voice Cloning:** Use `speed: 0.90–0.95` with `cross_fade_duration: 0.18` and `remove_silence: false` so natural breath rhythm stays intact.
   - **Sentence Rhythm:** Write shorter natural spoken clauses with punctuation (commas, ellipses, rhetorical questions) so prosody breathes like a human storyteller.
2. **Breath Gaps Between Beats:**
   - Set `beat_gap: 0.32–0.42` seconds (and `tail_pad: 0.45–0.65`s). Never cram consecutive beats at `0.08s`.
3. **Scene Breathing Room & Transitions:**
   - Aim for **5.5–8.5 seconds per visual beat** (only 1.8–3.0s for a short punchy opening hook if desired).
   - Use **`sceneBlend(t, start, end, 0.60)`** (`0.55–0.65s` cubic ease glide / zoom-dive / crossfade) between scenes — never jerky 1-frame snap cuts unless intentionally synced to a beat drop.
4. **Anti-Pill Typography:**
   - Default to `caption_style: "editorial-clean"` (`kinearc-captions.js`) — clean floating typography with soft optical drop shadow, generous word spacing, and zero dark pill boxes stacking across the frame.

---

## 3. Multi-Mood Personal Voice Cloning (`kinearc voice`)

You can clone your own voice from **clean 6–12 second voice recordings** (voice only, zero BGM/echo) and assign different emotional deliveries per storyboard beat so narration sounds genuinely expressive rather than monotone:

```bash
# 1. Save your base personal voice profile (warm conversational tone)
python scripts/kinearc_cli.py voice profile save \
  --name saya --engine f5 --lang id \
  --ref-audio samples/saya_calm.wav \
  --ref-text "Transkrip persis sesuai kata yang kamu ucapkan di rekaman."

# 2. Add extra emotional mood references for expressive variation per scene
python scripts/kinearc_cli.py voice profile add-mood \
  --name saya --mood excited \
  --ref-audio samples/saya_excited.wav \
  --ref-text "Transkrip rekaman versi bersemangat..."

python scripts/kinearc_cli.py voice profile add-mood \
  --name saya --mood curious \
  --ref-audio samples/saya_curious.wav \
  --ref-text "Transkrip rekaman versi bertanya penasaran..."
```

Then in `storyboard.json`, use `"voice": "profile:saya"`, `"speed": 0.93`, and optionally override `"voice_mood": "excited"` or `"curious"` (plus `"speed"` / `"rate"`) on individual beats!

---

## 4. Mode 2 & Mode 3 CLI Workflow (`kinearc face`)

Turn any raw talking-head video into a clean `clipper` or `hybrid` 9:16 short:

```bash
# 1. Crop 9:16, trim dead-air (>0.72s) while keeping natural human breaths,
#    align word timestamps via faster-whisper, and extract 60fps voice envelope
python scripts/kinearc_cli.py face prepare \
  --video raw_talking.mp4 --out-dir my_clip --lang id --min-silence 0.72

# 2. Compose Mode 2 (Clipper) or Mode 3 (Hybrid Face + Coded macOS/Diagram Cards)
python scripts/kinearc_cli.py face compose \
  --plate my_clip/face_trimmed.mp4 --out-dir my_clip --mode hybrid \
  --words my_clip/audio/words.json --voice-wav my_clip/audio/voice.wav \
  --hook "KENAPA AI BUTUH CODE?" \
  --cards cards.json --bgm audio/bgm.wav

# 3. Render final 1080x1920 @ 60fps MP4 with transparent overlay composited over footage
python scripts/kinearc_cli.py render --project my_clip/kinearc.project.json --out my_clip/out/final.mp4
```

---

## 5. Strict Voice-First Audio Hierarchy & Scene-Matched SFX

**Rule #1: Narration is ALWAYS the loudest, clearest hero element.** SFX and BGM must support the story — never compete with or startle over spoken words.

| Bus | Target Level / Settings | Rules |
| :--- | :--- | :--- |
| **Voice (Hero)** | `voice_vol: 1.08–1.15`, `voice_polish: true`, final master `loudnorm: true` (`-14 LUFS`) | Crisp broadcast clarity; zero distortion or masking. |
| **BGM (Bed)** | `bgm_vol: 0.16–0.22`, automatic sidechain ducking under voice (`--duck-threshold 0.025`, `--duck-ratio 5.5`) | Bespoke **ACE-Step-1.5** instrumental matching topic energy (`kinearc bgm acestep`), seamlessly looped/trimmed. |
| **SFX (Subtle Accent)** | `sfx_duck: true`, `sfx_vol: 0.65–0.78`, individual cue volumes **`0.14–0.28`** | Sidechain-compressed under narration (`audio_mix.py --sfx-duck`) so SFX automatically tuck down whenever the narrator speaks! |

### Scene-to-SFX Audit Checklist (Mandatory Before Mixing)
Before rendering, audit EVERY cue in `cues.json` against its exact visual action:
1. **No Mismatched Cartoon / Novelty Sounds in Serious Moments:** Never place goofy cartoon creaks, boings, or harsh metallic clangs on scientific/engineering visuals.
2. **Match Physical Material & Scale:**
   - Highway truck driving → soft distant vehicle pass / gentle road air roll (low-passed `cutoff_hz: 1800`, `volume: 0.22`), NOT loud screeching brakes.
   - Precision magnetic trap / cryogenics → soft glassy air shimmer or gentle cold breath (`volume: 0.18–0.22`).
   - Road bump vibration test → short muffled low-frequency suspension thump (`cutoff_hz: 700`, `volume: 0.24`), NOT a creaking wooden door.
   - UI window slide / map route / verified stamp → feather-light paper/UI tick (`volume: 0.16–0.22`).
   - Whimsical mosquito comparison → tiny subtle soft pop/sparkle (`volume: 0.18`).
3. **Space Cues Out:** Keep SFX sparse (`1–2` subtle cues per 6–8s scene) so the viewer's ears stay relaxed and focused on the explanation.
