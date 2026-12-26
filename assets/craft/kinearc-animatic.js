/**
 * kinearc-animatic.js - Draws the "sketch" part of a shot_plan.json with plain grey shapes and one coloured hero.
 * Used by `kinearc animatic`. Format: references/animatic.md.
 */

const EASE = {
  smooth: (k) => (k < 0.5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2),
  fall: (k) => k * k,
  snap: (k) => 1 - Math.pow(1 - k, 4),
  pull: (k) => Math.pow(k, 2.2),
  steady: (k) => k,
};
const HERO = "#F2641A";
const REST = { x: 0.5, y: 0.5, w: 0.2, h: 0.2, turn: 0 };
const paint = (tone) => (tone === "hero" ? HERO : `hsl(220 8% ${Math.round(tone * 100)}%)`);

/** Value of keyed properties at time t. Each key arrives at its own `t`; what it leaves out stays as it was. */
export function at(keys, t, base) {
  let prev = { ...base, ...keys[0] };
  for (const key of keys.slice(1)) {
    const next = { ...prev, ...key };
    if (t < next.t) {
      const start = next.t - Math.min(key.time ?? Infinity, next.t - prev.t);
      if (t <= start) return prev;
      const k = EASE[key.ease ?? "smooth"]((t - start) / (next.t - start));
      const out = { ...prev };
      for (const p of Object.keys(base)) out[p] = p === "zoom" ? prev[p] * Math.pow(next[p] / prev[p], k) : prev[p] + (next[p] - prev[p]) * k;
      if ("zoom" in base && next.zoom !== prev.zoom) {
        const w = (1 / prev.zoom - 1 / out.zoom) / (1 / prev.zoom - 1 / next.zoom);
        for (const p of ["x", "y"]) out[p] = prev[p] + (next[p] - prev[p]) * w;
      }
      return out;
    }
    prev = next;
  }
  return prev;
}

function item(g, el, t, start, W, H, colour) {
  const from = el.at ?? start;
  if (t < from || (el.until !== undefined && t >= el.until)) return;
  const p = at(el.keys ?? [{ t: start, ...el }], t, { ...REST });
  const S = Math.min(W, H), k = el.in ? EASE.snap(Math.min(1, (t - from) / 0.25)) : 1;
  const off = { rise: 1, drop: -1 }[el.in] ?? 0, grow = el.in === "grow" ? k : 1;
  const many = el.repeat ?? { n: 1, dx: 0, dy: 0 };
  g.fillStyle = g.strokeStyle = colour;
  for (let i = 0; i < many.n; i++) {
    g.save();
    g.translate((p.x + i * (many.dx ?? 0)) * W, (p.y + i * (many.dy ?? 0) + off * (1 - k)) * H);
    g.rotate((p.turn * Math.PI) / 180);
    const w = p.w * S * grow, h = p.h * S * grow;
    g.beginPath();
    if (el.text) {
      g.font = `700 ${h}px sans-serif`; g.textAlign = "center"; g.textBaseline = "middle";
      g.fillText(el.text, 0, 0);
    } else if (el.shape === "round") { g.ellipse(0, 0, w / 2, h / 2, 0, 0, Math.PI * 2); g.fill();
    } else if (el.shape === "wedge") { g.moveTo(0, -h / 2); g.lineTo(w / 2, h / 2); g.lineTo(-w / 2, h / 2); g.fill();
    } else { g.roundRect(-w / 2, -h / 2, w, h, Math.min(w, h) * (el.soft ?? 0)); g.fill(); }
    g.restore();
  }
}

export function drawAnimatic(g, plan, t, W, H) {
  const n = Math.max(0, plan.shots.findLastIndex((s) => t >= s.start - 1e-6));
  const shot = plan.shots[n], s = shot.sketch;
  g.setTransform(1, 0, 0, 1, 0, 0);
  g.fillStyle = paint(s.ground);
  g.fillRect(0, 0, W, H);
  const cam = at(s.camera ?? [{ t: shot.start }], t, { x: 0.5, y: 0.5, zoom: 1 });
  g.save();
  g.translate(W / 2, H / 2); g.scale(cam.zoom, cam.zoom); g.translate(-cam.x * W, -cam.y * H);
  for (const el of s.world ?? []) if (!el.front) item(g, el, t, shot.start, W, H, paint(el.tone ?? 0.4));
  item(g, s.hero, t, shot.start, W, H, HERO);
  for (const el of s.world ?? []) if (el.front) item(g, el, t, shot.start, W, H, paint(el.tone ?? 0.4));
  g.restore();
  const size = Math.round(Math.min(W, H) / 26), text = `${n + 1}  ${shot.hero_as}`;
  g.font = `500 ${size}px sans-serif`; g.textAlign = "left"; g.textBaseline = "middle";
  g.fillStyle = "#fff"; g.fillRect(size * 0.7, H - size * 2.5, g.measureText(text).width + size, size * 1.8);
  g.fillStyle = "#111"; g.fillText(text, size * 1.2, H - size * 1.55);
}
