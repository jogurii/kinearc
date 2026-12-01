# Character-Led Viral Explainer Styles & Deterministic Lip-Sync

Research & production guide for faceless TikTok, YouTube Shorts, and Instagram Reels channels that use a **consistent recurring character or narrator host** to explain concepts — dramatically lifting retention and viewer recall over faceless stock-footage slideshows.

---

## 1. The 5 Proven Character-Explainer Archetypes

| # | Archetype | Viral Reference Vibe | `kinearc` Engine / Pipeline | Best Niches |
|---|---|---|---|---|
| 1 | **Minimalist Ink / Stick Figure** | Casually Explained, Sam O'Nella, Ink Explainers | `kinearc-character.js` (`style: "ink-stick"`, 12fps organic ink boil + gestures + lip-sync) | Psychology, self-improvement, finance, life hacks, dry humor |
| 2 | **Geometric Editorial Mascot** | Kurzgesagt / Swiss vector host | `kinearc-character.js` (`style: "editorial-mascot"`, clean architectural silhouette + pointing arm) | Science, geopolitics, brand stories, tech explainers |
| 3 | **Talking Object / Brand Emblem** | Talking brain, lightbulb, gear, fruit, phone | `kinearc-character.js` (`style: "talking-object"`, squash-and-stretch audio reaction) | Quick trivia, health facts, product myths, coding tips |
| 4 | **Chiaroscuro Halftone Narrator** | Inspired by Tohid Golkar's halftone dot-matrix portrait reel | `kinearc-character.js` (`style: "halftone-host"`, monochrome dot-matrix silhouette + architectural open-corner brackets + minimal voice meter) | Design commentary, philosophy, AI/tech hot takes, luxury/editorial essays |
| 5 | **3D Clay / Matte Mannequin Host** | Zack D. Films / minimalist 3D clay explainers | `kinearc asset3d procedural --kind mannequin` OR `Hunyuan3D-2` + `UniRig` + `MoMask` rendered via `kinearc blender --eevee` | Anatomy, mechanical physics, "What if..." simulations, engineering |

---

## 2. Deterministic 60fps Lip-Sync (Zero Drift)

Every character style in `kinearc-character.js` is **100% deterministic** under `window.kinearc.seek(t)` — no wall-clock drift, perfect frame alignment in 60fps MP4 exports:

1. When `kinearc storyboard compile` or `dub` runs (or via `kinearc voice envelope`), `voice_engine.py` extracts **`audio/voice_envelope.json`**:
   - `amp`: normalized 60fps RMS loudness (`0.0–1.0`)
   - `viseme`: frame-by-frame mouth shape (`rest`, `aa`, `ee`, `oh`, `fv`, `mbp`) informed by `words.json`
2. `universal_overlay.html` automatically fetches `../audio/voice_envelope.json` and drives the character's mouth, talk-bob, breathing, blinks, and gestures directly from `t`.

---

## 3. Directing a Character So It Feels Alive (Not Robotic)

1. **Hook Reaction in the First 1.5s:** Start Beat 1 (`hook`) with an expressive pose (`"character_pose": "shock"` or `"point_up"`) paired with a strong visual hook (`comment_hook` or `wordography_title`).
2. **Change Pose Every Beat:** Rotate poses intentionally as the narrative shifts:
   - `shock` -> myth / surprising claim
   - `explain` -> mechanism breakdown
   - `point_up` / `point_left` -> pointing directly toward a diagram, 3D plate, or `paper_highlight`
   - `think` -> rhetorical question / pause
   - `celebrate` -> punchline / payoff
3. **Never Collide with Captions or Platform Rail:** Place side-hosts around `x: 780..830, y: 1020..1120` (above the caption line `y: 1375` and clear of the TikTok/Reels right-rail buttons) or center-stage `x: 501, y: 900` on gallery-polarity (`tohid-gallery`) solo explainers.
4. **Build a Signature Cast:** Save a dedicated F5-TTS voice profile (`kinearc voice profile save --name host_id ...`) and lock one character style + palette across every episode so returning viewers recognize your channel in the first 0.3 seconds.

---

## 4. Storyboard Configuration Example

```json
{
  "title": "Kenapa Otak Suka Menunda?",
  "theme": "tohid-gallery",
  "caption_style": "wordography-bold",
  "voice": "profile:host_id",
  "character": {
    "style": "ink-stick",
    "x": 501,
    "y": 930,
    "scale": 1.35,
    "ink": "#111111",
    "headFill": "#EFEFEF",
    "accent": "#9E2F20"
  },
  "beats": [
    { "id": "hook", "character_pose": "shock", "narration": "Otakmu bukan malas — dia sedang *panik*!" },
    { "id": "explain", "character_pose": "explain", "narration": "Saat tugas terasa terlalu besar, amigdala menganggapnya *ancaman*." },
    { "id": "fix", "character_pose": "point_up", "narration": "Cukup pecah jadi langkah *dua menit* pertama." }
  ]
}
```
