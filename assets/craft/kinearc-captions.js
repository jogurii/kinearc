/**
 * kinearc-captions.js — Anti-Pill Hand-Crafted Editorial Captions, Callouts & Minimal HUD
 * Zero-dependency ES module locked to 9:16 social safe zones (x: [72..930], y: [220..1560]).
 *
 * Default style is `editorial-clean`: ZERO clunky dark pill boxes around text.
 * Uses crisp optical depth shadow, generous proportional kerning, smooth spring word pop,
 * and surgical typographic contrast (Tohid Golkar / hand-edited motion design craft).
 */

import { clamp01, easeOutCubic, springProgress } from "./kinearc-gl3d.js";

export const SAFE_9_16 = { x0: 72, x1: 930, y0: 220, y1: 1560, cx: 501 };

function roundRectPath(ctx, x, y, w, h, r) {
  const rr = Math.min(r, w * 0.5, h * 0.5);
  ctx.beginPath();
  ctx.moveTo(x + rr, y);
  ctx.arcTo(x + w, y, x + w, y + h, rr);
  ctx.arcTo(x + w, y + h, x, y + h, rr);
  ctx.arcTo(x, y + h, x, y, rr);
  ctx.arcTo(x, y, x + w, y, rr);
  ctx.closePath();
}

export function findActiveChunk(chunks, t) {
  if (!Array.isArray(chunks) || chunks.length === 0) return null;
  for (let i = 0; i < chunks.length; i++) {
    const c = chunks[i];
    const nextStart = i + 1 < chunks.length ? chunks[i + 1].start : c.end + 0.35;
    if (t >= c.start - 0.04 && t < Math.min(c.end + 0.28, nextStart - 0.02)) {
      return c;
    }
  }
  return null;
}

/**
 * Draw deterministic hand-crafted captions inside the 9:16 safe zone.
 *
 * Supported `style` values:
 *   - `editorial-clean` (DEFAULT): Zero pill box. Clean floating kinetic typography with
 *     layered optical drop shadow, generous word spacing, subtle active word lift & hairline underline.
 *   - `minimal-cinema`: Ultra-refined movie-grade subtitle with gentle opacity reveal and zero clutter.
 *   - `wordography-bold`: Tohid Golkar-inspired stark weight contrast (300 light vs 900 bold emphasis).
 *   - `karaoke-pill`: Optional legacy pill mode (only used when explicitly requested).
 */
export function drawKineticCaptions(ctx, chunks, t, opts = {}) {
  const chunk = findActiveChunk(chunks, t);
  if (!chunk || !chunk.words || chunk.words.length === 0) return;

  const {
    cx = SAFE_9_16.cx,
    y = 1375,
    fontSize = 62,
    fontFamily = "'Segoe UI', 'Helvetica Neue', 'Inter', system-ui, sans-serif",
    style = "editorial-clean",
    activeColor = "#fde047",
    emphasisColor = "#fb7185",
    baseColor = "#ffffff",
    dimColor = "rgba(255, 255, 255, 0.68)",
    pillBg = "rgba(9, 12, 20, 0.72)",
    strokeColor = "rgba(4, 6, 12, 0.82)",
    shadowColor = "rgba(0, 0, 0, 0.78)",
    strokeWidth = null,
    uppercase = false,
  } = opts;

  const enter = springProgress(t - chunk.start, { duration: 0.22, damping: 16, stiffness: 280 });
  const slideY = (1 - enter) * 14;
  const alphaWrap = clamp01((t - chunk.start + 0.04) / 0.11);

  ctx.save();
  ctx.translate(cx, y + slideY);
  ctx.globalAlpha = alphaWrap;
  ctx.textBaseline = "middle";
  ctx.textAlign = "left";

  const gap = Math.round(fontSize * 0.40); // Generous breathing gap so active/long words never collide!
  const measured = chunk.words.map((w) => {
    const label = uppercase ? String(w.word).toUpperCase() : String(w.word);
    const isActive = t >= w.start - 0.02 && t <= w.end + 0.08;
    const isEmph = Boolean(w.emphasis);
    let weight = 800;
    if (style === "minimal-cinema") weight = isActive || isEmph ? 700 : 500;
    else if (style === "wordography-bold") weight = isActive || isEmph ? 900 : 300;
    else weight = isActive || isEmph ? 900 : 700;
    ctx.font = `${weight} ${fontSize}px ${fontFamily}`;
    return { ...w, label, weight, isActive, isEmph, width: ctx.measureText(label).width };
  });

  const totalW = measured.reduce((acc, m) => acc + m.width, 0) + gap * Math.max(0, measured.length - 1);
  const maxSafeW = 810;

  // Legacy pill mode ONLY when explicitly requested (`style === "karaoke-pill"`)
  if (style === "karaoke-pill") {
    const padX = 34;
    const padY = 22;
    const boxW = Math.min(830, totalW + padX * 2);
    const boxH = fontSize + padY * 2;
    ctx.save();
    ctx.shadowColor = "rgba(0, 0, 0, 0.45)";
    ctx.shadowBlur = 24;
    ctx.shadowOffsetY = 8;
    roundRectPath(ctx, -boxW * 0.5, -boxH * 0.5, boxW, boxH, 24);
    ctx.fillStyle = pillBg;
    ctx.fill();
    ctx.restore();
  }

  const fitScale = totalW > maxSafeW ? maxSafeW / totalW : 1;
  ctx.scale(fitScale, fitScale);

  let cursorX = -totalW * 0.5;
  for (const m of measured) {
    const isSpoken = t > m.end + 0.08;
    const pop = m.isActive ? springProgress(t - m.start, { duration: 0.16, damping: 14, stiffness: 320 }) : 0;
    const maxScaleDelta = Math.min(0.085, 16 / Math.max(120, m.width));
    const wordScale = style === "minimal-cinema" ? (m.isActive ? 1.0 + 0.035 * pop : 1.0) : (m.isActive ? 1.0 + maxScaleDelta * pop : 1.0);
    const wordCx = cursorX + m.width * 0.5;

    ctx.save();
    ctx.translate(wordCx, m.isActive ? -4 * pop : 0);
    ctx.scale(wordScale, wordScale);
    ctx.font = `${m.weight} ${fontSize}px ${fontFamily}`;
    ctx.textAlign = "center";

    // Crisp surgical underline under active emphasis words (zero chunky box!)
    if ((m.isActive || m.isEmph) && style !== "karaoke-pill") {
      const lineP = m.isActive ? easeOutCubic(clamp01((t - m.start) / 0.14)) : 1;
      const lineW = m.width * lineP;
      ctx.save();
      ctx.fillStyle = m.isEmph ? emphasisColor : activeColor;
      ctx.globalAlpha = m.isActive ? 0.92 : 0.42;
      ctx.fillRect(-lineW * 0.5, fontSize * 0.52, lineW, m.isEmph ? 4.5 : 3);
      ctx.restore();
    }

    // Layered optical depth shadow (reads effortlessly over bright or dark 3D plates without a pill!)
    ctx.save();
    ctx.shadowColor = shadowColor;
    ctx.shadowBlur = shadowColor === "transparent" ? 0 : 22;
    ctx.shadowOffsetX = 0;
    ctx.shadowOffsetY = shadowColor === "transparent" ? 0 : 5;
    const sw = strokeWidth !== null ? strokeWidth : (style === "minimal-cinema" ? 3.2 : 4.6);
    if (sw > 0) {
      ctx.lineJoin = "round";
      ctx.lineWidth = sw;
      ctx.strokeStyle = strokeColor;
      ctx.strokeText(m.label, 0, 0);
    }

    if (m.isEmph) {
      ctx.fillStyle = m.isActive || isSpoken ? emphasisColor : "#fda4af";
    } else if (m.isActive) {
      ctx.fillStyle = activeColor;
    } else if (isSpoken) {
      ctx.fillStyle = baseColor;
    } else {
      ctx.fillStyle = dimColor;
    }
    ctx.fillText(m.label, 0, 0);
    ctx.restore();

    ctx.restore();
    cursorX += m.width + gap;
  }

  ctx.restore();
}

/**
 * Draw an architectural pointer callout line + clean open-rule label (zero bulky rounded pill!).
 */
export function drawCalloutArrow(ctx, targetX, targetY, labelX, labelY, label, progress, opts = {}) {
  const p = clamp01(progress);
  if (p <= 0.01) return;
  const {
    accent = "#38bdf8",
    textColor = "#ffffff",
    fontSize = 28,
  } = opts;

  const lineP = easeOutCubic(clamp01(p * 1.4));
  const txtP = easeOutCubic(clamp01((p - 0.16) / 0.55));
  const elbowX = labelX > targetX ? targetX + (labelX - targetX) * 0.45 : targetX - (targetX - labelX) * 0.45;
  const elbowY = labelY;

  ctx.save();
  // Precision optical target node
  ctx.beginPath();
  ctx.arc(targetX, targetY, 9 + 10 * (1 - lineP), 0, Math.PI * 2);
  ctx.strokeStyle = accent;
  ctx.globalAlpha = 0.65 * p;
  ctx.lineWidth = 2;
  ctx.stroke();

  ctx.globalAlpha = p;
  ctx.beginPath();
  ctx.arc(targetX, targetY, 5, 0, Math.PI * 2);
  ctx.fillStyle = accent;
  ctx.fill();

  // Razor-thin 2-segment architectural leader line
  const seg1 = clamp01(lineP * 2);
  const seg2 = clamp01(lineP * 2 - 1);
  ctx.beginPath();
  ctx.moveTo(targetX, targetY);
  ctx.lineTo(targetX + (elbowX - targetX) * seg1, targetY + (elbowY - targetY) * seg1);
  if (seg2 > 0) {
    ctx.lineTo(elbowX + (labelX - elbowX) * seg2, elbowY);
  }
  ctx.strokeStyle = accent;
  ctx.lineWidth = 2.5;
  ctx.lineCap = "square";
  ctx.stroke();

  if (txtP > 0.02) {
    ctx.font = `700 ${fontSize}px 'Segoe UI', 'Helvetica Neue', system-ui, sans-serif`;
    const tw = ctx.measureText(label).width;
    const alignRight = labelX < targetX;
    const tx = alignRight ? labelX - 12 : labelX + 12;

    ctx.save();
    ctx.globalAlpha = txtP * p;
    ctx.shadowColor = "rgba(0, 0, 0, 0.82)";
    ctx.shadowBlur = 16;
    ctx.shadowOffsetY = 3;
    ctx.fillStyle = textColor;
    ctx.textAlign = alignRight ? "right" : "left";
    ctx.textBaseline = "bottom";
    ctx.fillText(label, tx, labelY - 6);

    // Subtle precision underline rule extending from elbow
    ctx.shadowColor = "transparent";
    ctx.fillStyle = accent;
    const ux = alignRight ? tx - tw : tx;
    ctx.fillRect(ux, labelY + 1, tw * txtP, 2.5);
    ctx.restore();
  }
  ctx.restore();
}

/**
 * Draw an architectural open-corner KPI readout (Tohid Golkar square-bracket framing, zero rounded pill).
 */
export function drawStatPill(ctx, x, y, value, subtitle, progress, opts = {}) {
  const p = clamp01(progress);
  if (p <= 0.01) return;
  const { accent = "#fbbf24", textColor = "#ffffff", width = 310, height = 112 } = opts;
  const pop = springProgress(p, { duration: 0.45, damping: 16, stiffness: 230 });
  const hw = width * 0.5;
  const hh = height * 0.5;
  const cLen = 18;

  ctx.save();
  ctx.translate(x, y + (1 - pop) * 14);
  ctx.globalAlpha = clamp01(p * 2.2);

  // Open-corner architectural brackets instead of a chunky filled pill
  ctx.strokeStyle = accent;
  ctx.lineWidth = 2.5;
  const corners = [
    [-hw, -hh, 1, 1],
    [hw, -hh, -1, 1],
    [-hw, hh, 1, -1],
    [hw, hh, -1, -1],
  ];
  for (const [cx, cy, sx, sy] of corners) {
    ctx.beginPath();
    ctx.moveTo(cx, cy + sy * cLen);
    ctx.lineTo(cx, cy);
    ctx.lineTo(cx + sx * cLen, cy);
    ctx.stroke();
  }

  ctx.shadowColor = "rgba(0, 0, 0, 0.82)";
  ctx.shadowBlur = 18;
  ctx.shadowOffsetY = 4;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.font = "900 54px 'Segoe UI', 'Helvetica Neue', system-ui, sans-serif";
  ctx.fillStyle = accent;
  ctx.fillText(value, 0, -14);

  ctx.font = "300 22px 'Segoe UI', 'Helvetica Neue', system-ui, sans-serif";
  ctx.fillStyle = textColor;
  ctx.fillText(String(subtitle || "").toUpperCase(), 0, 30);
  ctx.restore();
}

/**
 * Draw sleek hairline top progress line + minimal editorial chapter eyebrow (zero rounded pill badge!).
 */
export function drawHeaderHud(ctx, W, t, total, tagText, opts = {}) {
  const { accent = "#e2e8f0", textColor = "#f8fafc", y = 248 } = opts;
  const prog = clamp01(t / Math.max(0.001, total));
  ctx.save();

  // Razor-thin 2px retention hairline across safe width
  const barX = SAFE_9_16.x0;
  const barW = SAFE_9_16.x1 - SAFE_9_16.x0;
  const barY = y - 22;
  ctx.fillStyle = "rgba(255, 255, 255, 0.18)";
  ctx.fillRect(barX, barY, barW, 2.5);
  ctx.fillStyle = accent;
  ctx.fillRect(barX, barY, Math.max(4, barW * prog), 2.5);

  if (tagText) {
    ctx.shadowColor = "rgba(0, 0, 0, 0.72)";
    ctx.shadowBlur = 12;
    ctx.shadowOffsetY = 2;
    // Small geometric square marker + clean light/bold editorial eyebrow (no pill!)
    ctx.fillStyle = accent;
    ctx.fillRect(barX, y + 6, 8, 8);
    ctx.font = "600 22px 'Segoe UI', 'Helvetica Neue', system-ui, sans-serif";
    ctx.fillStyle = textColor;
    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    ctx.fillText(String(tagText).toUpperCase(), barX + 18, y + 10);
  }
  ctx.restore();
}
