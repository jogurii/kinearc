# Director Shot Sheet & High-Craft Animation Standard (`kinearc`)

Use this specification at **Gate 1** whenever planning a narrative short, explainer, or story video so every shot is directed on paper before any scene code is written.

---

## 1. The No-Repeat Scene & Shot Variety Law

Viewers drop off when a video camps on the same static room and camera angle for 15 seconds while the narrator talks. Enforce these structural rules in every storyboard.

A **scene** is one idea in one place. A **shot** is one camera framing inside it. A scene usually holds 1-3 shots, so a calm scene length and frequent visual change work together. This table sets the pacing for every profile, and `kinearc audit --profile <name>` checks the last two columns:

| Profile | Target scene | Target shot | Audit: min average scene | Audit: longest shot |
| :--- | :--- | :--- | :--- | :--- |
| `fast-shorts` | 2-6 s | 1.2-3.0 s | 1.2 s (guide only) | 3.0 s |
| `human-explainer` | 5.5-9.0 s | 2.5-4.5 s, up to 6.0 s on a key beat | 4.0 s | 6.0 s |
| `cinematic` | 6-12 s | 4-10 s | 4.5 s | 10.0 s |

When a scene has several shots, give their `beats[]` the same `scene_id` so the audit measures the scene as a whole. The longest-shot check runs when beats carry `camera_preset` or `framing`; a keyword event inside a shot counts as a visible change and restarts the clock. A style profile may narrow a range for its own look. Real speaker footage follows the speaker's cadence.

1. **High Visual Variety (No Camped Angles):** Never hold one static framing in one room past the longest-shot limit above. Every new story beat brings a visible change: a new camera angle, a new room/location, a visual metaphor cutaway, or a zoomed primary-source evidence insert.
2. **Target Shot Density:**
   - `45-60s` explainer: **12-18 distinct shots** in about 6-9 scenes.
   - `60-95s` story short (`human-explainer`): **16-26 distinct shots**, quicker during hook/escalation/climax and longest on key emotional or proof beats.
   - `fast-shorts`: divide the runtime by the target shot length (a `30s` short needs at least 10 shots).
3. **30-Degree / Scale-Jump Rule (Zero Identical Back-to-Back Cuts):** Never cut from `Medium Front` to `Medium Front` in the same room. Every consecutive cut must change at least ONE of:
   - **Shot scale** (`Wide Establishing` -> `Medium Two-Shot` -> `Over-the-Shoulder` -> `Tight Close-Up` -> `POV Insert`),
   - **Camera angle** (`>= 30 deg` shift, e.g. front-left -> side profile -> low-angle -> high-angle), or
   - **Set / Medium** (main room -> cutaway metaphor -> zoomed real-world proof screenshot -> new location).
4. **Show Abstract Concepts via Cutaways:** Whenever narration mentions a process, loop, rejection, comparison, or distant event, **cut away to visualize it** instead of leaving the narrator seated in the same chair.
5. **Hard Cuts Inside Acts, Signature Transitions Across Acts:** Do not spam slow fancy transitions (`0.65s` iris/page-turn) on every 2-second cut. Use **crisp hard cuts on the voiceover beat** for rapid shot-to-shot escalation, and reserve signature dual-frame transitions (`keyhole_iris`, `journal_page_turn`, `camera_match_cut`) strictly for **Act / Location Shifts** so both pacing and transitions stay punchy.
6. **Full-Screen In-World Artifact Inserts & Escalating Montages:** Break up 3D camera shots with crisp full-screen in-world artifacts (phone screens, official forms, support tickets, error modals, real evidence quotes) and rapid escalating counter montages (e.g. Day 1 -> Day 10 -> Day 41 shifting from neutral to urgent accent) to reset visual attention and heighten stakes.
7. **Seamless Loop-Back Outro (Optional for Shorts/Reels):** When fitting the story, frame the final shot or camera tilt so it visually connects back to Shot 1 for an effortless rewatch loop.

---

## 2. Mandatory 12-Field Director Shot Sheet (Gate 1 Template)

Every shot in `STORYBOARD.md` (and `beats[]` in `storyboard.json`) defines all 12 fields before Gate 1 approval. Write `n/a` where a field does not apply, such as `portrait_and_lipsync` in a chart shot. Be specific: `"character explains"` and `"camera moves"` do not tell anyone what to build.

| # | Field | Exact Requirement |
| :--- | :--- | :--- |
| 1 | `shot_id`, `scene_id` & `time_est` | Sequential shot ID (`S01`, `S02`, ...), the scene it belongs to (`scene_01`) and an estimated window (`00:00.0-00:03.2`). |
| 2 | `beat_purpose` | Narrative role: `Hook` / `Setup` / `Escalation` / `Proof` / `Cutaway` / `Twist` / `Payoff` / `CTA`. |
| 3 | `narration` | Clean, human-edited spoken line (already polished via `humanizer` / `anti-ai-writer`) with `*emphasis*` words marked. |
| 4 | `voice_style` | Natural delivery note & optional subtle expression cue (e.g. `calm conversational`, `slight dry disbelief`, `quiet beat before reveal`). Never force exaggerated cartoon acting. |
| 5 | `set_and_lighting` | Exact room/set + lighting mood & color temperature (e.g. `Warm lounge desk lamp` -> `Cold red/blue monitor glow` -> `Dim corridor overhead`). |
| 6 | `camera_preset_and_framing` | Exact `kinearc-camera.js` preset + shot size + motion arc (e.g. `overTheShoulder | Tight -> slowPushIn onto laptop screen`). |
| 7 | `blocking_and_action` | Exact character placement, posture, prop interaction, and frame cycle (e.g. `Seated left of desk, hands typing 4-frame loop -> hands freeze when error pops`). |
| 8 | `secondary_life` | What keeps the world alive: cameo/co-character reaction, background NPC motion, monitor cursor/scroll, steam, blinking server LEDs, subtle camera breath (`drift: 0.006`). |
| 9 | `portrait_and_lipsync` | Dialogue portrait emotion (`neutral`, `curious`, `focused`, `amused`, `skeptical`, `concerned`) driven by `kinearc-puppet.js` 4-mouth lip-sync + natural blinks, OR `HIDDEN` during full-screen POV/evidence shots. |
| 10 | `evidence_or_fx` | Optional zoomed `1.5x` real primary-source screenshot/quote (cropped clean for `360x640` mobile), kinetic highlight, subtle impact micro-shake, or depth-of-field shift. |
| 11 | `transition_out` | Exact exit transition + duration (`cut_on_beat`, `keyhole_iris 0.65s`, `journal_page_turn 0.60s`, `camera_match_cut`, `diagonal_wipe 0.55s`) using dual-frame `bufA`/`bufB` compositing (never hard-cut to black void). |
| 12 | `sfx_cues` | Visually motivated `"See it -> Hear it"` foley cues with relative offset & level (e.g. `+0.15s keyboard_type 0.22`, `+1.80s error_thud 0.26`), keeping room ambience at `0.04-0.05`. |

---

## 3. Six Animation Craft Laws (What Makes It Feel Alive)

1. **Anticipation -> Velocity Snap -> Settle:** Never use flat linear interpolation (`t`) for entrances, camera dollies, or prop pops. Use `easeOutQuart`, `easeInOutCubic`, or `easeOutBack` so motion has physical weight.
2. **Lip-Sync + Periodic Blinks (Zero Frozen Portraits):** Drive talking portraits from 60fps `voice_envelope.json` via `assets/craft/kinearc-puppet.js` (`closed`, `half`, `open`, `wide` + natural periodic eye blinks), keeping portraits grounded (no twitchy vertical bobbing).
3. **Velocity-Gated Full-Body Sprites:** Expand lead characters to **8-12+ distinct poses** (multi-frame typing, gesturing, leaning, reacting, walking). Gate walk cycles strictly on horizontal velocity (`selectSpriteFrame`) so characters never slide or moonwalk when stopped.
4. **Lighting & Atmosphere Arc:** Shift lighting temperature and intensity across acts to reinforce emotion instead of holding one flat lighting state from start to finish.
5. **Anti-Flicker 3D Discipline (`kinearc-camera.js`):** Always pair `configureCleanRenderer` (`near >= 0.15`), `applyFloorAntiFlicker` (`LinearMipmapLinearFilter` + max anisotropy on 3D floors/walls while keeping `NearestFilter` on 2D pixel sprites), `configureCleanShadowLight` (`normalBias: 0.03`), and `preventZFighting` (`polygonOffset` on rugs/posters/decals).
6. **Pre-Production Asset Derivation (Gate 1 -> Gate 2):** Immediately extract a checklist from the completed Shot Sheet listing every unique:
   - Character poses & 4-mouth lip-sync portrait strips needed (`kinearc sprite-prep`),
   - 3D rooms, cutaway sets, and hero props needed,
   - Real primary-source screenshots needed (pre-cropped for `360px` phone legibility),
   - BGM loop + exact dry tactile foley cues needed (checking `brand/CATALOG.md` first before generating anything new).
