# Changing what the hero is

Five transformations with code in `assets/craft/kinearc-morph.js`. Each has a cause the viewer can see, and each takes the time of its hit, so it can be locked to `hits.json`. They return plain numbers and work with canvas, SVG, CSS or WebGL. `examples/hero-morphs/` in the public repository chains all five.

| Function | What happens | Good for | Avoid when |
| :--- | :--- | :--- | :--- |
| `slotIn` | It falls into a gap that fits and completes the thing | Titles, names, logos | The gap is not visible for at least half a second before the hit |
| `worldSwap` | It stays still, everything around it changes | Fast, repeated hits | The worlds share a background colour or outline, or a world lasts under 0.4 s. It is a hard cut; use `openFrom` (`references/flowing-transitions.md`) for a flowing piece |
| `scaleReveal` | The camera pulls back and it was a small part of something big | Surprise, a change of place | The big object already shows at the start, or the hero ends below 3% of the frame |
| `stretch` | It is pulled into another shape and keeps its area | Long notes, a mouth, a line, a road | The bar gets thinner than 3% of the frame |
| `flood` | It grows until it is the background and a new hero enters | A new section, a colour change | It was used once already; a second time looks like a wipe |

## Using them

1. Pick the thing the hero turns into first, then the function. A change needs both: the function moves it, the new surroundings tell the viewer what it is now.
2. Keep position, size and colour equal on both sides of a cut. Use the output of the last function as the input of the next.
3. Let every world react on its hit: rays grow, a pan shakes, a lamp box drops in. `worldSwap` returns `enter` for this.
4. Hold each new form for 0.5 s or more. Do not chain more than three changes without a rest.
5. Use at most one of each per piece, except `worldSwap`.
6. Put the plan through `kinearc shots` before drawing, and again with `--video` on the animatic.

`motionBlur` opens the shutter at `t`, so a hard cut on a beat stays clean. The example copies the module into its own `scenes/` folder, because the renderer serves only the project folder.
