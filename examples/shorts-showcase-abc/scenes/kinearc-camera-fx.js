/**
 * kinearc-camera-fx.js — Deterministic Camera Physics (Handheld Breathing, Spring & Impact Recoil).
 * Zero-dependency ES module for Canvas2D / WebGL2 scenes driven strictly by `t`.
 */

export function dampedSpring(dt, { stiffness = 240, damping = 18 } = {}) {
  if (dt <= 0) return 0;
  const w0 = Math.sqrt(Math.max(1, stiffness));
  const zeta = damping / (2 * w0);
  if (zeta < 1) {
    const wd = w0 * Math.sqrt(1 - zeta * zeta);
    return 1 - Math.exp(-zeta * w0 * dt) * (Math.cos(wd * dt) + (zeta / Math.sqrt(1 - zeta * zeta)) * Math.sin(wd * dt));
  }
  return 1 - Math.exp(-w0 * dt) * (1 + w0 * dt);
}

/**
 * Sample deterministic micro handheld breathing + impact recoil at time `t`.
 * Returns `{ dx, dy, rot, scale }` in pixel / radian units.
 */
export function sampleCameraFx(t, opts = {}) {
  const {
    handheld = 0.0,
    seed = 17,
    impacts = [],
    impactStrength = 12,
    impactDecay = 9.5,
  } = opts;

  let dx = 0;
  let dy = 0;
  let rot = 0;
  let scale = 1;

  if (handheld > 0) {
    const s = seed * 0.713;
    dx += (Math.sin(t * 1.37 + s) * 0.62 + Math.sin(t * 2.91 + s * 1.7) * 0.38) * 5.5 * handheld;
    dy += (Math.cos(t * 1.13 + s * 1.3) * 0.65 + Math.sin(t * 2.43 + s * 0.4) * 0.35) * 4.5 * handheld;
    rot += Math.sin(t * 0.89 + s * 2.1) * 0.0045 * handheld;
  }

  for (let i = 0; i < impacts.length; i++) {
    const it = Number(impacts[i]);
    if (!Number.isFinite(it)) continue;
    const dt = t - it;
    if (dt < 0 || dt > 0.65) continue;
    const env = Math.exp(-dt * impactDecay);
    const osc = Math.sin(dt * 48 + i * 1.9);
    const osc2 = Math.cos(dt * 37 + i * 2.7);
    dx += osc * impactStrength * env;
    dy += osc2 * impactStrength * 0.72 * env;
    rot += osc * 0.008 * env;
    scale += 0.018 * env * Math.cos(dt * 26);
  }

  return { dx, dy, rot, scale };
}
