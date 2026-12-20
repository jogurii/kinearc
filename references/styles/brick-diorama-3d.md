# Style Profile: Brick & Toy-Diorama 3D (`brick-diorama-3d`)

Use this profile for 9:16 or 16:9 explainers, storytelling shorts, or product breakdowns built from tactile, beveled brick/toy-diorama `.glb` assets rendered in Three.js (`kinearc-glb3d.js`) or Blender (`blender_scene_render.py`).

## Visual Identity
- **Construction:** Every prop, creature, or set piece is built from consistent brick proportions and beveled edges via `kinearc forge3d brick-export` or `kinearc forge3d brick-kit` (shared panel texture, never flat un-beveled cubes).
- **Consistency First:** Lock one brick scale, one bevel radius, one camera lens (`35-50mm` equivalent, gentle tilt-shift/diorama feel), and one lighting rig in `design-manifest.json`. New props reuse the same material family and only change their signature silhouette and accent color.
- **Lighting & Grade:** Soft studio key light + warm rim light + grounded contact shadow on a matte diorama plinth. Default grade: `assets/looks/film-hangat.json` (or `netral.json` for bright daylight sets), offered as a separate layer on the Gate 2 option board (`kinearc board`).
- **Typography & Safe Zones:** Bold rounded or geometric display titles with clean dark/light separation; keep all copy inside `9:16` safe zone `x: [72..930]`, `y: [220..1560]`. Never float busy HUD badges over the hero diorama.

## Recommended Pipeline
1. **Gate 1:** Lock concept, palette, and `design-manifest.json` (`kinearc manifest init <dir> --style brick-diorama-3d --title "..."`).
2. **Asset Prep:**
   - Procedural brick props/sets: `kinearc forge3d brick-export` / `kinearc forge3d brick-kit` -> `.glb`.
   - Organic or hero sculpted props: generate 4-view sheet via `kinearc comfy run` -> `kinearc forge3d sheet-split` -> `kinearc forge3d views-to-3d` -> `kinearc forge3d mesh-clean` -> `kinearc forge3d mesh-paint`.
   - Animated mascots: `kinearc forge3d rig-chains`.
3. **Gate 2:** Render 2-3 hero stills (`kinearc stills`) with 2-3 LUT options and present on an interactive mix board (`kinearc board build`).
4. **Gate 3 & 4:** Voice-first audio audition (tactile wood/plastic click foley from Sonniss GDC), render at 60fps, grade via `kinearc-grade.js` / `kinearc grade apply`, and verify Approved vs Final side-by-side on a Gate 4 board.
