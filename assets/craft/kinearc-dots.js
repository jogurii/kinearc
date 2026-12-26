/**
 * kinearc-dots.js - Pictures printed from dots, where every picture is built from the dots of the one before.
 *
 * printDots    turns drawings into a list of dots [x, y, radius, part]
 * pairDots     decides which dot goes where, in one shared order, so that the flow has a direction
 * dotAt        the place of one dot on its way through the pictures
 * dotPaths     all dots at time t, each stretched along its way while the shutter is open
 * strokeDots   draws them in one colour; call it twice with the same paths to change colours inside a clip
 *
 * All of it is a pure function of time. Use as many dots as the fullest picture has; in the others they lie on top of each other.
 */

const ease = (k) => k * k * k * (10 - 15 * k + 6 * k * k);

/** `drawings` is a list of (ctx) => void, drawn in black at full size. `part` is the index in that list, to time parts apart. */
export function printDots(drawings, { width, height, cell = 8, shade = () => 1 }) {
  const cols = Math.floor(width / cell), rows = Math.floor(height / cell), dots = [];
  const ctx = new OffscreenCanvas(cols, rows).getContext("2d", { willReadFrequently: true });
  drawings.forEach((draw, part) => {
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, cols, rows);
    ctx.scale(1 / cell, 1 / cell);
    draw(ctx);
    const { data } = ctx.getImageData(0, 0, cols, rows);
    for (let y = 0; y < rows; y++) for (let x = 0; x < cols; x++) {
      const ink = data[(y * cols + x) * 4 + 3] / 255;
      if (ink > 0.3) dots.push([(x + 0.5) * cell, (y + 0.5) * cell, cell * (0.34 + 0.16 * ink) * shade(x, y), part]);
    }
  });
  return dots;
}

/** Orders for pairDots: left to right, or clockwise around a point starting at the bottom. */
export const byColumn = (d) => d[0] + d[1] * 0.0004;
export const byAngle = (cx, cy) => (d) => Math.atan2(d[0] - cx, cy - d[1]) + Math.hypot(d[0] - cx, d[1] - cy) * 0.00005;

const order = (list, key) => list.map((d, i) => [key(d), i]).sort((a, b) => a[0] - b[0]).map((p) => p[1]);

/** Targets in the order of `from`: the dot that is first by keyFrom gets the target that is first by keyTo, and so on. */
export function pairDots(from, to, keyFrom = byColumn, keyTo = keyFrom) {
  if (!to.length || to.length > from.length) throw new Error(`pairDots needs 1 to ${from.length} targets, got ${to.length}. Start from the fullest picture.`);
  const a = order(from, keyFrom), b = order(to, keyTo), out = new Array(from.length);
  a.forEach((i, rank) => { out[i] = to[b[Math.floor((rank * to.length) / from.length)]]; });
  return out;
}

/**
 * Writes [x, y, radius] at time t into `out`. `legs` is [[leaves, lands, target, bow = 0], ...] in time order, without overlap.
 * bow bends the way sideways, in pixels. Returns the number of finished legs, plus 0.5 while the dot is on its way.
 */
export function dotAt(start, legs, t, out, { thin = 0.5 } = {}) {
  let [x, y, r] = start, done = 0;
  for (const [leaves, lands, to, bow = 0] of legs) {
    if (t <= leaves) break;
    if (t >= lands) { [x, y, r] = to; done++; continue; }
    const k = ease((t - leaves) / (lands - leaves)), mid = Math.sin(Math.PI * k);
    const dx = to[0] - x, dy = to[1] - y, far = Math.hypot(dx, dy) || 1, side = Math.min(1, far / 200) * bow * mid;
    x += dx * k - (dy / far) * side;
    y += dy * k + (dx / far) * side;
    r = (r + (to[2] - r) * k) * (1 - thin * mid);
    done += 0.5;
    break;
  }
  out[0] = x; out[1] = y; out[2] = r;
  return done;
}

/** `place(i, t, out)` writes [x, y, radius] for dot i. Returns one path per radius step of 1/3 px. */
export function dotPaths(count, t, place, { shutter = 1 / 220 } = {}) {
  const paths = [], a = [0, 0, 0], b = [0, 0, 0];
  for (let i = 0; i < count; i++) {
    place(i, t - shutter / 2, a);
    place(i, t + shutter / 2, b);
    const step = Math.max(0, Math.round(b[2] * 3)), path = (paths[step] ??= new Path2D());
    path.moveTo(a[0], a[1]);
    if (Math.abs(b[0] - a[0]) + Math.abs(b[1] - a[1]) < 0.4) path.lineTo(a[0] + 0.02, a[1]);
    else path.lineTo(b[0], b[1]);
  }
  return paths;
}

export function strokeDots(ctx, paths, color) {
  ctx.strokeStyle = color;
  ctx.lineCap = "round";
  paths.forEach((path, step) => { ctx.lineWidth = Math.max(0.5, step / 1.5); ctx.stroke(path); });
}
