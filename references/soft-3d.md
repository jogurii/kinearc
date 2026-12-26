# Rubber 3D objects that melt into each other

`assets/craft/kinearc-soft3d.js` draws toy-like objects with soft shadows on a wall. The whole scene is one distance function, so a speech bubble can stretch into a pipe and a ball can bulge through it, without a cut. In one test a piece built this way was judged professional in its first finished render, after the concept and the look had been picked from an animatic and stills.

Use it for a small number of simple, round objects. For real products or detailed models use `references/3d.md`.

```html
<!doctype html><meta charset="utf-8"><style>body{margin:0}canvas{display:block}</style>
<canvas id="c" width="1080" height="1920"></canvas>
<script>window.ready = new Promise((r) => { window.sceneReady = r; });</script>
<script type="module">
import { createSoft3D, keys, ring, hop } from "./kinearc-soft3d.js";
const stage = createSoft3D({
  canvas: document.getElementById("c"),
  colors: [[0.6, 0.8, 0.9], [0.035, 0.1, 0.62], [1, 0.16, 0.07]], // 0 wall, 1 body, 2 hero
  scene: `
    uniform float stretch; uniform vec3 at, size;
    vec2 scene(vec3 p) {
      float body = box(p - vec3(0, stretch, -.2), vec3(mix(.8, .16, stretch), mix(.5, 1.1, stretch), .18), .18);
      body = melt(body, stick(p, vec3(-.4, -.3, -.2), vec3(-.7, -.8 + stretch, -.2), .09), .14);
      return nearer(vec2(p.z + .55, 0.), nearer(vec2(body, 1.), vec2(egg(p - at, size), 2.)));
    }`,
});
const HIT = 1.5;
window.kinearc = { totalDuration: 2.5, seek: (t) => stage.draw(t, (time) => {
  const squash = 0.2 * ring(time, HIT);
  return {
    stretch: keys(time, 0, [HIT - 0.4, HIT, 1]),
    at: [0, 0.1 + 0.3 * hop(time, HIT, 0.4), 0.2],
    size: [0.2 * (1 + squash * 0.6), 0.2 * (1 - squash), 0.2],
    camera: { yaw: 0.1, pitch: 0.09, distance: 7.5 },
  };
}) };
window.sceneReady();
</script>
```

- Shapes: `box(p, half size, corner)`, `ball(p, r)`, `egg(p, radii)`, `stick(p, a, b, r)`, `ringShape(p, radius, thickness)`. Join with `melt(a, b, softness)`, cut with `carve(body, tool, softness)`, choose the closest object with `nearer`.
- The frame reaches from -1 to 1 along its short side. The wall is a plane behind the objects, here at `z = -.55`.
- `dim: 1` turns day into night, and `lamps: [[x, y, z, strength]]` light the wall and the objects. To make an object itself glow, or to draw lines on it, pass a `paint` function.
- `state` is called several times per frame for motion blur, so it must depend on `time` only.

## What made it work
1. **One cast.** The same three balls played every part. The body changed from one object to the next, and nothing was replaced off screen.
2. **Few colours.** One wall colour, one body colour, one strong colour for the hero only. Night is the same scene with the light changed.
3. **Move first, land on the hit.** The change takes 0.4-0.5 s and ends on the beat. `ring` starts after the hit, never on it, or the picture jumps in one frame.
4. **Hide a change of shape behind something.** When a flat body turns into something hollow, such as a bowl, slide the new part in from outside the frame and shrink the old body into it. Blending two distances shows ghost edges halfway.
5. **Keep small objects out of the shadow's reach** until they enter: something parked just outside the frame still throws its shadow into the picture.

Check stills every 0.05-0.1 s through each change, not only at the resting poses.
