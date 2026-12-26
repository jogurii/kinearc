/**
 * kinearc-flow.js - Moves one shot into the next without a cut.
 *
 * glide      a value that travels through targets like a weight on a spring; it never changes speed abruptly
 * arrive     0 to 1 for things that come in one after another and settle
 * leave      0 to 1 for things that go out one after another, quicker than they came
 * carry      the hero's pose between shots: position, size and turn on one curve, stretched along its speed
 * openFrom   the next world opens inside a growing circle around the hero
 * riseText   a line of text that rises letter by letter from behind its own baseline, and leaves upwards
 *
 * Every function is a pure function of time. `at` is when something lands, so it can be a beat from hits.json.
 */

const clamp01 = (x) => Math.min(1, Math.max(0, x));
const lerp = (a, b, k) => a + (b - a) * k;

/** Unit spring step that first reaches 1 after `time` seconds. bounce 0 is calm, 0.5 is rubber. */
export function spring(since, time = 0.4, bounce = 0.15) {
  if (since <= 0) return 0;
  const z = 0.85 - 0.75 * Math.min(1, Math.max(0, bounce)), root = Math.sqrt(1 - z * z);
  const w = (Math.PI - Math.acos(z)) / (time * root), wd = w * root;
  return 1 - Math.exp(-z * w * since) * (Math.cos(wd * since) + (z / root) * Math.sin(wd * since));
}

/**
 * Value at time t for targets [[landing time, value, { time, bounce }?], ...]. The first entry is where it starts.
 * A new target may begin before the last movement ends; the movements add up, so nothing jerks.
 */
export function glide(t, targets, { time = 0.45, bounce = 0.12 } = {}) {
  let value = targets[0][1];
  for (let i = 1; i < targets.length; i++) {
    const [at, to, own = {}] = targets[i], d = own.time ?? time;
    value += (to - targets[i - 1][1]) * spring(t - at + d, d, own.bounce ?? bounce);
  }
  return value;
}

/** Item `i` of a group lands at `at + i * gap`. Goes slightly past 1 and returns, depending on bounce. */
export const arrive = (t, { at, i = 0, gap = 0.04, time = 0.4, bounce = 0.18 }) => spring(t - (at + i * gap) + time, time, bounce);

/** Item `i` of a group starts to go at `at + i * gap`. A small step back comes first. */
export function leave(t, { at, i = 0, gap = 0.025, time = 0.28, back = 0.06 }) {
  const k = clamp01((t - at - i * gap) / time);
  return k * k * k * (1 + back) - back * Math.sin(Math.PI * k) * (1 - k);
}

/**
 * The hero's pose. `poses` is [{ at, x, y, w, h, turn, time?, bounce? }, ...]; `at` is when it lands there.
 * Returns the pose plus the direction and amount of stretch: draw it rotated to `along`, scaled by (sx, sy), rotated back.
 */
export function carry(t, poses, { time = 0.5, bounce = 0.1, give = 0.00006, most = 0.25 } = {}) {
  const read = (at, p) => glide(at, poses.map((k) => [k.at, k[p] ?? 0, { time: k.time ?? time, bounce: k.bounce ?? bounce }]));
  const pose = { x: read(t, "x"), y: read(t, "y"), w: read(t, "w"), h: read(t, "h"), turn: read(t, "turn") };
  const step = 1 / 240, vx = (read(t + step, "x") - read(t - step, "x")) / (2 * step), vy = (read(t + step, "y") - read(t - step, "y")) / (2 * step);
  const s = Math.min(most, Math.hypot(vx, vy) * give);
  return { ...pose, vx, vy, along: Math.atan2(vy, vx), sx: 1 + s, sy: 1 / (1 + s) };
}

/**
 * Draw the next world inside a circle that grows from (x, y) and covers the frame after `time`. Draw the old world first
 * and the hero last, so that it stays on top of both.
 */
export function openFrom(ctx, t, { at, x, y, width, height, time = 0.45, r = 0 }, drawNext) {
  if (t < at) return false;
  const k = clamp01((t - at) / time), far = Math.hypot(Math.max(x, width - x), Math.max(y, height - y)) + 2;
  ctx.save();
  if (k < 1) {
    ctx.beginPath();
    ctx.arc(x, y, lerp(r, far, k * k * (3 - 2 * k)), 0, Math.PI * 2);
    ctx.clip();
  }
  drawNext(ctx);
  ctx.restore();
  return k >= 1;
}

/** Text in the current font and fillStyle, left edge x, baseline y. It lands at `at` and goes at `out`. Returns its width. */
export function riseText(ctx, t, text, x, y, { at, out = Infinity, size, gap = 0.028, time = 0.38, bounce = 0.08, spacing = 0 }) {
  ctx.save();
  ctx.beginPath();
  ctx.rect(x - size, y - size * 1.05, 40 * size, size * 1.35);
  ctx.clip();
  ctx.textAlign = "left";
  ctx.textBaseline = "alphabetic";
  let left = x;
  [...text].forEach((letter, i) => {
    const up = 1 - arrive(t, { at, i: i - text.length + 1, gap, time, bounce }), gone = out === Infinity ? 0 : leave(t, { at: out, i, gap: gap * 0.6 });
    if (up < 1 && gone < 1) ctx.fillText(letter, left, y + size * 1.4 * (up - gone));
    left += ctx.measureText(letter).width + spacing;
  });
  ctx.restore();
  return left - x;
}
