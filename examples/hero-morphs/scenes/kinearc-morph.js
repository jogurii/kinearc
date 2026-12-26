/**
 * kinearc-morph.js - Five ways for one hero to become something else, each with a visible cause.
 *
 * slotIn       it falls into a gap that fits and becomes part of the thing
 * worldSwap    it stays still while the world around it changes
 * scaleReveal  the camera pulls back and it was a small part of something big
 * stretch      it is pulled into another shape, keeping its area
 * flood        it grows until it is the background, and a new hero can enter
 *
 * Every function is a pure function of time and returns numbers, so it works with canvas, SVG, CSS or WebGL.
 * `hit` is the moment the viewer and the ear should agree on; movement before it is worked out backwards.
 */

export const clamp01 = (x) => Math.min(1, Math.max(0, x));
export const lerp = (a, b, k) => a + (b - a) * k;
export const easeInOut = (x) => {
  const u = clamp01(x);
  return u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2;
};
export const easeOut = (x, power = 4) => 1 - Math.pow(1 - clamp01(x), power);

/** Damped wobble that starts at zero on the hit. */
export const wobble = (since, freq = 4, damping = 9) => (since <= 0 ? 0 : Math.exp(-damping * since) * Math.sin(2 * Math.PI * freq * since));

/**
 * Fall into a gap. The hero touches its place exactly on `hit`, squashes, and pushes its neighbours apart.
 * Move the left neighbour by -push and the right one by +push.
 */
export function slotIn(t, { hit, from, slot, fall = 0.36, squash = 0.22, shove = 0.16 }) {
  const [x0, y0, r0] = from;
  const [x1, y1, r1] = slot;
  const k = clamp01((t - hit + fall) / fall);
  const u = t - hit;
  const speed = k > 0 && k < 1 ? k : 0;
  const s = u > 0 ? squash * wobble(u + 1 / 16, 4, 9) : -0.14 * speed;
  const r = lerp(r0, r1, k);
  return { x: lerp(x0, x1, k), y: lerp(y0, y1, k * k) + (u > 0 ? r1 * s : 0), rx: r * (1 + s), ry: r / (1 + s), push: r1 * shove * wobble(u, 3.2, 8), landed: u >= 0 };
}

/**
 * Keep the hero still and change what surrounds it. The new world is complete in shape on its hit; `enter` runs 0 to 1
 * after it for parts that grow, and `beat` is a short pulse for the hero itself.
 */
export function worldSwap(t, hits, { settle = 0.2, pulse = 0.12 } = {}) {
  let index = -1;
  while (index + 1 < hits.length && t >= hits[index + 1]) index++;
  const since = index < 0 ? 0 : t - hits[index];
  return { index, since, enter: index < 0 ? 0 : easeOut(since / settle), beat: index < 0 ? 0 : pulse * Math.exp(-14 * since) };
}

/**
 * Pull the camera back from the hero until the whole object shows. The zoom moves by equal ratios, so the speed looks
 * even, and it arrives on `hit`. `focus` is the hero in the big picture; `pin` and `rest` are where it sits on screen.
 */
export function scaleReveal(t, { start, hit, focus, pin, rest = pin, zoomFrom, zoomTo = 1 }) {
  const k = easeInOut((t - start) / (hit - start));
  const zoom = Math.exp(lerp(Math.log(zoomFrom), Math.log(zoomTo), k));
  const w = zoomFrom === zoomTo ? k : (zoomFrom - zoom) / (zoomFrom - zoomTo);
  const sx = lerp(pin[0], rest[0], w);
  const sy = lerp(pin[1], rest[1], w);
  return { zoom, x: sx - focus[0] * zoom, y: sy - focus[1] * zoom, progress: k };
}

/** Use the camera of scaleReveal on a 2D context: world units go in, screen pixels come out. */
export function applyCamera(ctx, cam) {
  ctx.translate(cam.x, cam.y);
  ctx.scale(cam.zoom, cam.zoom);
}

/**
 * Pull a ball of radius `r` into a bar `length` long. The area stays the same, so it gets thinner as it gets longer.
 * It is at full length on `hit` and recoils. `amount` can also be given directly, to let it go again.
 */
export function stretch(t, { start, hit, r, length, amount = null }) {
  const k = amount ?? Math.pow(clamp01((t - start) / (hit - start)), 2.2);
  const recoil = amount === null ? 0.06 * wobble(t - hit, 5, 9) : 0;
  const full = Math.max(2 * r, lerp(2 * r, length, k) * (1 + recoil));
  const area = Math.PI * r * r;
  // capsule of total length L and thickness d: d * (L - d) + pi * d^2 / 4 = area
  const c = 1 - Math.PI / 4;
  const d = (full - Math.sqrt(Math.max(0, full * full - 4 * c * area))) / (2 * c);
  return { half: Math.max(0, (full - d) / 2), thickness: d };
}

/** Draw the bar of stretch() around (x, y). `bend` in pixels lowers the middle: positive is a smile. */
export function drawBar(ctx, { half, thickness }, x, y, colour, bend = 0) {
  ctx.strokeStyle = colour;
  ctx.lineWidth = thickness;
  ctx.lineCap = "round";
  ctx.beginPath();
  ctx.moveTo(x - half, y - bend / 2);
  ctx.quadraticCurveTo(x, y + bend * 1.5, x + half + 0.01, y - bend / 2);
  ctx.stroke();
}

/**
 * Grow until the hero is the background. It bursts on `hit` and reaches the farthest corner after `time`.
 * Draw the next scene on top once `covered` is true.
 */
export function flood(t, { hit, from, width, height, time = 0.3 }) {
  const [x, y, r] = from;
  const far = Math.hypot(Math.max(x, width - x), Math.max(y, height - y)) + 2;
  const k = clamp01((t - hit) / time);
  return { x, y, r: lerp(r, far, k * k * (3 - 2 * k)), covered: k > 1 - 1e-6 };
}

/**
 * Average several moments of the shutter into one frame. The shutter opens at `t`, so a hard cut stays clean.
 * `draw(ctx, t)` must paint the whole frame.
 */
export function motionBlur(ctx, t, draw, { samples = 8, shutter = 0.5, fps = 60, layer }) {
  const inner = layer.getContext("2d");
  for (let i = 0; i < samples; i++) {
    inner.setTransform(1, 0, 0, 1, 0, 0);
    draw(inner, t + (i / samples) * (shutter / fps));
    ctx.globalAlpha = 1 / (i + 1);
    ctx.drawImage(layer, 0, 0);
  }
  ctx.globalAlpha = 1;
}
