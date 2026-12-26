# Moving into the next shot without a cut

A run of hard cuts makes a short piece feel cheap, however good each picture is. In the professional reel studied for this guide no shot change happens within one frame: the hero stays on screen, everything else leaves, and the next things arrive around it. `kinearc shots plan.json --video cut.mp4` lists hard cuts and fails above one per ten seconds. If the owner wants a cut style, put `"cuts": "hard"` next to `"shots"`.

Code: `assets/craft/kinearc-flow.js`. `at` is a landing time, so give it a beat from `hits.json`.

| Function | Use |
| :--- | :--- |
| `carry(t, poses)` | The hero's position, size and turn through all shots, on one curve. It stretches a little along its path. |
| `leave(t, { at, i })` | Old things go out one after another in 0.2-0.35 s, speeding up. Start them before the hero lands. |
| `arrive(t, { at, i })` | New things come in one after another and settle. The first lands on the beat, the rest follow. |
| `openFrom(ctx, t, { at, x, y, ... }, drawNext)` | The next ground opens as a circle from the hero. For a change of colour. |
| `riseText(ctx, t, text, x, y, { at, out, size })` | A line of text comes up from behind its baseline, letter by letter, and leaves upwards. |
| `glide(t, targets)` | Any other value: camera, bend, a counter. A new target may start early without a jerk. |

## Order of a transition (about 0.5-0.7 s)
1. The hero gathers for the move: a small lean or squash, 0.08-0.12 s.
2. The old things leave, those nearest the hero first.
3. The hero travels and lands on the beat.
4. The new things arrive from the hero outwards, 0.03-0.05 s apart.
5. Everything rests. Give the new picture at least 0.6 s before the next change.

## Objects that melt into each other
`assets/craft/kinearc-soft3d.js` draws rubber-like 3D objects from one distance function: a bubble stretches into a pipe, a ball bulges through it. Example and lessons: `references/soft-3d.md`.

## Pictures made of dots
`assets/craft/kinearc-dots.js` prints every picture from the same dots, so each one is built from the one before. It suits a printed, ticket or screen look. The hero stays a solid shape on top.

```js
const page = printDots([drawTitle, drawTable], { width: 1080, height: 1920, cell: 8 }); // the fullest picture
const dial = pairDots(page, printDots([drawDial], size), byAngle(540, 960));
const legs = page.map((d, i) => [[1.6 + 0.1 * noise[i], 2 + 0.05 * noise[i], dial[i], 120]]); // leaves, lands, target, bow
const paths = dotPaths(page.length, t, (i, at, out) => dotAt(page[i], legs[i], at, out));
strokeDots(ctx, paths, "#18222B");
```

- Pair by column when things move sideways or fall, by angle when they gather into something round.
- Land the parts on the beats: `d[3]` is the index of the drawing a dot belongs to, one per letter or bar.
- To print a second word later, append spare dots to the fullest picture that lie on top of existing ones.
- Dots that stream all the time can hide the hits. Give the parts already printed a small answer on each hit.
- Render with `--crf 4`: at the default quality the plain ground between dense dots changes colour slightly from shot to shot.

## Rules
- Write the hero's poses for the whole piece first, as one list. If two neighbouring poses are far apart in size and place, move the camera instead of the hero.
- Reuse parts: bars of one shot can become the ticks of the next. That is stronger than bringing in new things.
- One group moves at a time besides the hero.
- Plan shots of 1.5 s or longer on average. `kinearc shots` refuses a plan under 1.4 s.
- `worldSwap` from `kinearc-morph.js` changes the picture in one frame. Open the new world with `openFrom` unless cuts are wanted.
- How long a piece rests is a matter of style and is not checked: approved pieces ranged from almost never still to still half of the time.
