/**
 * kinearc-overlay-engine.js — Anti-Pill, Designer-Grade JSON-Driven Shorts Overlay Engine.
 *
 * Built around editorial discipline & hand-crafted motion design:
 *   - ZERO pill spam: clean kinetic typography, hairline rules, open-corner architectural frames.
 *   - Built-in themes: `ink-editorial` (default), `ink-gallery`, `noir-documentary`,
 *     `tech-blueprint`, `editorial-highlight`, `clean-cinema`.
 *   - Modules: `anchor_callout`, `stat_pill` (open-corner KPI), `gauge_meter`, `split_compare`,
 *     `zoom_reticle`, `xray_loupe`, `impact_ring`, `comment_hook`, `paper_highlight`,
 *     `wordography_title` (conceptual letterform animation!).
 *   - Optional deterministic 60fps `character` narrator + `camera_fx` micro-recoil.
 */

import { clamp01, easeOutCubic, lerp, smoothstep, springProgress } from "./kinearc-gl3d.js";
import { SAFE_9_16, drawCalloutArrow, drawHeaderHud, drawKineticCaptions, drawStatPill } from "./kinearc-captions.js";
import { renderCharacterHost } from "./kinearc-character.js";
import { sampleCameraFx } from "./kinearc-camera-fx.js";

export const OVERLAY_THEMES = {
  "ink-editorial": {
    accent: "#9E2F20", // Terracotta rust
    secondary: "#105A80", // Deep architectural teal
    danger: "#ef4444",
    gold: "#f8fafc",
    safe: "#10b981",
    text: "#ffffff",
    dimText: "rgba(255, 255, 255, 0.62)",
    surfaceBg: "rgba(0, 0, 0, 0.52)",
    pillBg: "rgba(0, 0, 0, 0.72)",
    captionStyle: "wordography-bold",
    scrimTop: 0.52,
    scrimBot: 0.76,
    bgSolid: "#000000",
  },
  "ink-gallery": {
    accent: "#111111",
    secondary: "#9E2F20",
    danger: "#b91c1c",
    gold: "#9E2F20",
    safe: "#15803d",
    text: "#111111",
    dimText: "rgba(17, 17, 17, 0.56)",
    surfaceBg: "rgba(255, 255, 255, 0.84)",
    pillBg: "rgba(240, 240, 240, 0.90)",
    captionStyle: "wordography-bold",
    scrimTop: 0.0,
    scrimBot: 0.0,
    bgSolid: "#EFEFEF",
  },
  "noir-documentary": {
    accent: "#e2e8f0",
    secondary: "#38bdf8",
    danger: "#ef4444",
    gold: "#f59e0b",
    safe: "#10b981",
    text: "#ffffff",
    dimText: "rgba(248, 250, 252, 0.66)",
    surfaceBg: "rgba(6, 7, 10, 0.58)",
    pillBg: "rgba(6, 7, 10, 0.80)",
    captionStyle: "editorial-clean",
    scrimTop: 0.58,
    scrimBot: 0.80,
    bgSolid: "#06070a",
  },
  "tech-blueprint": {
    accent: "#38bdf8",
    secondary: "#fbbf24",
    danger: "#fb7185",
    gold: "#fbbf24",
    safe: "#34d399",
    text: "#ffffff",
    dimText: "rgba(248, 250, 252, 0.68)",
    surfaceBg: "rgba(9, 13, 24, 0.55)",
    pillBg: "rgba(9, 13, 24, 0.78)",
    captionStyle: "editorial-clean",
    scrimTop: 0.55,
    scrimBot: 0.78,
    bgSolid: "#0a0f1a",
  },
  "editorial-highlight": {
    accent: "#facc15",
    secondary: "#f43f5e",
    danger: "#f43f5e",
    gold: "#facc15",
    safe: "#22c55e",
    text: "#ffffff",
    dimText: "rgba(255, 255, 255, 0.70)",
    surfaceBg: "rgba(18, 18, 22, 0.62)",
    pillBg: "rgba(18, 18, 22, 0.86)",
    captionStyle: "editorial-clean",
    scrimTop: 0.42,
    scrimBot: 0.68,
    bgSolid: "#111216",
  },
  "clean-cinema": {
    accent: "#cbd5e1",
    secondary: "#94a3b8",
    danger: "#fb7185",
    gold: "#fde047",
    safe: "#34d399",
    text: "#ffffff",
    dimText: "rgba(255, 255, 255, 0.64)",
    surfaceBg: "rgba(8, 10, 16, 0.36)",
    pillBg: "rgba(8, 10, 16, 0.52)",
    captionStyle: "minimal-cinema",
    scrimTop: 0.22,
    scrimBot: 0.55,
    bgSolid: "#080a10",
  },
};

export function sampleAnchor2D(anchorsData, name, t, fallback = [540, 960]) {
  const pts = anchorsData?.tracks?.[name];
  if (!Array.isArray(pts) || pts.length === 0) return { x: fallback[0], y: fallback[1], visible: true };
  if (t <= pts[0].t) return pts[0];
  const last = pts[pts.length - 1];
  if (t >= last.t) return last;
  let lo = 0;
  let hi = pts.length - 1;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (pts[mid].t <= t) lo = mid;
    else hi = mid;
  }
  const a = pts[lo];
  const b = pts[hi];
  const u = clamp01((t - a.t) / Math.max(1e-5, b.t - a.t));
  return {
    x: lerp(a.x, b.x, u),
    y: lerp(a.y, b.y, u),
    visible: Boolean(a.visible || b.visible),
  };
}

// Timelines saved before the themes were renamed keep their look.
function resolveThemeName(name = "") {
  if (Object.hasOwn(OVERLAY_THEMES, name)) return name;
  if (name.endsWith("-gallery")) return "ink-gallery";
  if (name.startsWith("editorial-")) return "editorial-highlight";
  return "ink-editorial";
}

/**
 * Architectural hairline gauge meter (no rounded box container).
 */
function drawGaugeMeter(ctx, item, p, theme) {
  const x = item.x ?? 501;
  const y = item.y ?? 500;
  const w = item.width ?? 480;
  const val = clamp01(lerp(item.from ?? 0, item.to ?? 1, easeOutCubic(p)));
  const accent = item.accent || theme.accent;
  const left = x - w * 0.5;
  ctx.save();
  ctx.globalAlpha = clamp01(p * 2.8);
  ctx.shadowColor = "rgba(0,0,0,0.78)";
  ctx.shadowBlur = 14;
  ctx.shadowOffsetY = 3;

  ctx.font = "300 22px 'Segoe UI', 'Helvetica Neue', system-ui, sans-serif";
  ctx.fillStyle = theme.text;
  ctx.textAlign = "left";
  ctx.textBaseline = "bottom";
  ctx.fillText(String(item.label || "LOAD").toUpperCase(), left, y - 6);

  ctx.textAlign = "right";
  ctx.font = "900 32px 'Segoe UI', 'Helvetica Neue', system-ui, sans-serif";
  ctx.fillStyle = accent;
  const pctTxt = item.unit ? `${Math.round(val * (item.max ?? 100))}${item.unit}` : `${Math.round(val * 100)}%`;
  ctx.fillText(pctTxt, left + w, y - 4);

  ctx.shadowColor = "transparent";
  ctx.fillStyle = "rgba(255,255,255,0.22)";
  ctx.fillRect(left, y + 6, w, 5);
  ctx.fillStyle = accent;
  ctx.fillRect(left, y + 6, Math.max(6, w * val), 5);
  // Crisp end tick
  ctx.fillRect(left + w * val - 1.5, y, 3, 17);
  ctx.restore();
}

/**
 * Architectural split comparison (thin central vertical divider + strong typography, zero pills).
 */
function drawSplitCompare(ctx, item, p, theme) {
  const y = item.y ?? 510;
  const pop = springProgress(p, { duration: 0.42, damping: 16, stiffness: 230 });
  const cards = [
    { cx: 295, title: item.left_title || "BEFORE", body: item.left_value || "", color: item.left_color || theme.danger },
    { cx: 707, title: item.right_title || "AFTER", body: item.right_value || "", color: item.right_color || theme.safe },
  ];

  ctx.save();
  ctx.globalAlpha = clamp01(p * 2.4);
  // Center precision vertical hairline divider
  ctx.fillStyle = "rgba(255,255,255,0.28)";
  ctx.fillRect(500, y - 48 * pop, 2, 96 * pop);

  for (const c of cards) {
    ctx.save();
    ctx.translate(c.cx, y + (1 - pop) * 16);
    ctx.shadowColor = "rgba(0,0,0,0.82)";
    ctx.shadowBlur = 18;
    ctx.shadowOffsetY = 4;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.font = "300 22px 'Segoe UI', 'Helvetica Neue', system-ui, sans-serif";
    ctx.fillStyle = theme.dimText;
    ctx.fillText(String(c.title).toUpperCase(), 0, -30);

    ctx.font = "900 44px 'Segoe UI', 'Helvetica Neue', system-ui, sans-serif";
    ctx.fillStyle = c.color;
    ctx.fillText(c.body, 0, 18, 345);

    // Subtle colored hairline below
    ctx.shadowColor = "transparent";
    ctx.fillStyle = c.color;
    ctx.fillRect(-52 * pop, 52, 104 * pop, 3);
    ctx.restore();
  }
  ctx.restore();
}

function drawZoomReticle(ctx, x, y, item, p, theme) {
  const r = (item.radius ?? 92) * (0.75 + 0.25 * easeOutCubic(p));
  const accent = item.accent || theme.accent;
  ctx.save();
  ctx.globalAlpha = clamp01(p * 2.4);
  ctx.strokeStyle = accent;
  ctx.lineWidth = 2.5;
  ctx.beginPath();
  ctx.arc(x, y, r, 0, Math.PI * 2);
  ctx.stroke();
  ctx.setLineDash([8, 10]);
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.arc(x, y, r + 14, 0, Math.PI * 2);
  ctx.stroke();
  ctx.restore();
}

/**
 * Optical X-Ray Loupe: concentric precision reticle + crosshair ticks + clean side readout.
 */
function drawXrayLoupe(ctx, x, y, item, p, theme) {
  const r = (item.radius ?? 108) * (0.8 + 0.2 * easeOutCubic(p));
  const accent = item.accent || theme.accent;
  ctx.save();
  ctx.globalAlpha = clamp01(p * 2.5);

  // Subtle dark optical rim contrast
  ctx.beginPath();
  ctx.arc(x, y, r, 0, Math.PI * 2);
  ctx.fillStyle = "rgba(16, 90, 128, 0.12)";
  ctx.fill();
  ctx.lineWidth = 3;
  ctx.strokeStyle = accent;
  ctx.stroke();

  // Four precision crosshair ticks
  ctx.lineWidth = 2;
  for (let i = 0; i < 4; i++) {
    const a = (i * Math.PI) / 2;
    ctx.beginPath();
    ctx.moveTo(x + Math.cos(a) * (r - 14), y + Math.sin(a) * (r - 14));
    ctx.lineTo(x + Math.cos(a) * (r + 12), y + Math.sin(a) * (r + 12));
    ctx.stroke();
  }

  if (item.label) {
    ctx.shadowColor = "rgba(0,0,0,0.85)";
    ctx.shadowBlur = 12;
    ctx.font = "700 24px 'Segoe UI', 'Helvetica Neue', system-ui, sans-serif";
    ctx.fillStyle = theme.text;
    ctx.textAlign = "center";
    ctx.textBaseline = "top";
    ctx.fillText(String(item.label).toUpperCase(), x, y + r + 18);
  }
  ctx.restore();
}

/**
 * Authentic, editorial comment-reply hook card (clean paper card, zero neon AI slop).
 */
function drawCommentHook(ctx, item, p, theme) {
  const cx = item.x ?? SAFE_9_16.cx;
  const y = item.y ?? 420;
  const w = Math.min(760, item.width ?? 680);
  const pop = springProgress(p, { duration: 0.36, damping: 15, stiffness: 260 });

  const author = item.author || "@viewer";
  const text = item.text || "Wait... how does this actually work?";

  ctx.save();
  ctx.translate(cx, y + (1 - pop) * 20);
  ctx.scale(0.92 + 0.08 * pop, 0.92 + 0.08 * pop);
  ctx.globalAlpha = clamp01(p * 2.8);

  ctx.font = "600 30px 'Segoe UI', 'Helvetica Neue', system-ui, sans-serif";
  // Wrap text to at most 2 lines
  const words = String(text).split(/\s+/);
  const lines = [];
  let line = "";
  for (const wd of words) {
    const test = line ? `${line} ${wd}` : wd;
    if (ctx.measureText(test).width > w - 96 && line) {
      lines.push(line);
      line = wd;
    } else {
      line = test;
    }
  }
  if (line) lines.push(line);
  const boxH = 74 + lines.slice(0, 2).length * 40;

  // Clean crisp editorial white card with subtle shadow & sharp 6px corner radius
  ctx.shadowColor = "rgba(0, 0, 0, 0.38)";
  ctx.shadowBlur = 28;
  ctx.shadowOffsetY = 10;
  ctx.fillStyle = "#f8fafc";
  ctx.beginPath();
  ctx.roundRect(-w * 0.5, -boxH * 0.5, w, boxH, 8);
  ctx.fill();

  // Sharp left accent bar (editorial reply indicator)
  ctx.shadowColor = "transparent";
  ctx.fillStyle = item.accent || theme.accent;
  ctx.fillRect(-w * 0.5, -boxH * 0.5, 6, boxH);

  // Author eyebrow
  ctx.textAlign = "left";
  ctx.textBaseline = "top";
  ctx.font = "700 20px 'Segoe UI', 'Helvetica Neue', system-ui, sans-serif";
  ctx.fillStyle = "#64748b";
  ctx.fillText(`REPLY TO ${author}`, -w * 0.5 + 28, -boxH * 0.5 + 18);

  // Comment copy
  ctx.font = "700 30px 'Segoe UI', 'Helvetica Neue', system-ui, sans-serif";
  ctx.fillStyle = "#0f172a";
  lines.slice(0, 2).forEach((ln, idx) => {
    ctx.fillText(ln, -w * 0.5 + 28, -boxH * 0.5 + 50 + idx * 38);
  });
  ctx.restore();
}

/**
 * Documentary quote block with animated highlighter sweep.
 */
function drawPaperHighlight(ctx, item, p, theme) {
  const cx = item.x ?? SAFE_9_16.cx;
  const y = item.y ?? 520;
  const w = Math.min(780, item.width ?? 700);
  const highlight = item.highlight || "";
  const quote = item.text || "";
  const sweep = easeOutCubic(clamp01((p - 0.15) / 0.55));

  ctx.save();
  ctx.translate(cx, y);
  ctx.globalAlpha = clamp01(p * 2.5);

  ctx.shadowColor = "rgba(0,0,0,0.42)";
  ctx.shadowBlur = 24;
  ctx.shadowOffsetY = 8;
  ctx.fillStyle = "#f5f3ef"; // warm editorial newsprint
  ctx.fillRect(-w * 0.5, -88, w, 176);

  ctx.shadowColor = "transparent";
  // Source masthead hairline
  ctx.fillStyle = "#111111";
  ctx.fillRect(-w * 0.5 + 32, -62, w - 64, 2);
  ctx.font = "600 18px 'Segoe UI', 'Helvetica Neue', system-ui, sans-serif";
  ctx.textAlign = "left";
  ctx.textBaseline = "bottom";
  ctx.fillStyle = "#525252";
  ctx.fillText(String(item.source || "ARCHIVE NOTE").toUpperCase(), -w * 0.5 + 32, -68);

  // Animated translucent marker sweep behind key phrase
  ctx.font = "800 34px Georgia, 'Times New Roman', serif";
  const textY = 6;
  const fullW = ctx.measureText(quote).width;
  const startX = -w * 0.5 + 32;
  if (highlight && quote.includes(highlight)) {
    const pre = quote.slice(0, quote.indexOf(highlight));
    const preW = ctx.measureText(pre).width;
    const hlW = ctx.measureText(highlight).width;
    ctx.fillStyle = item.marker || "rgba(250, 204, 21, 0.58)";
    ctx.fillRect(startX + preW - 6, textY - 24, (hlW + 12) * sweep, 44);
  } else {
    ctx.fillStyle = item.marker || "rgba(250, 204, 21, 0.45)";
    ctx.fillRect(startX - 4, textY - 24, Math.min(w - 64, fullW + 8) * sweep, 44);
  }

  ctx.fillStyle = "#111111";
  ctx.textBaseline = "middle";
  ctx.fillText(quote, startX, textY, w - 64);
  ctx.restore();
}

/**
 * Wordography conceptual kinetic title reveal.
 * Variants: `bracket` (TO/GO open-corner monogram), `invisible` (fading stem/glyphs),
 * `elevate` (podium letter lift like `win`), `split` (bold vs whisper-light weight contrast).
 */
function drawWordographyTitle(ctx, item, p, theme) {
  const cx = item.x ?? SAFE_9_16.cx;
  const y = item.y ?? 540;
  const word = String(item.text || "FOCUS");
  const eyebrow = item.eyebrow ? String(item.eyebrow).toUpperCase() : "";
  const variant = item.variant || "bracket";
  const accent = item.accent || theme.accent;
  const reveal = easeOutCubic(clamp01(p * 1.4));

  ctx.save();
  ctx.translate(cx, y);
  ctx.globalAlpha = clamp01(p * 2.4);
  ctx.shadowColor = "rgba(0,0,0,0.75)";
  ctx.shadowBlur = 18;
  ctx.shadowOffsetY = 4;

  const fontSize = item.font_size ?? 86;
  const hhEst = fontSize * 0.62;
  if (eyebrow) {
    ctx.font = "300 24px 'Segoe UI', 'Helvetica Neue', system-ui, sans-serif";
    ctx.fillStyle = theme.dimText;
    ctx.textAlign = "center";
    ctx.textBaseline = "bottom";
    ctx.fillText(eyebrow, 0, -(hhEst + 18));
  }

  ctx.textBaseline = "middle";
  ctx.textAlign = "center";

  if (variant === "bracket") {
    ctx.font = `900 ${fontSize}px 'Segoe UI', 'Helvetica Neue', system-ui, sans-serif`;
    const tw = ctx.measureText(word).width;
    const hw = tw * 0.5 + 34;
    const hh = fontSize * 0.62;
    const arm = 24 * reveal;
    ctx.shadowColor = "transparent";
    ctx.strokeStyle = accent;
    ctx.lineWidth = 3;
    for (const [sx, sy] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) {
      ctx.beginPath();
      ctx.moveTo(sx * hw, sy * (hh - arm));
      ctx.lineTo(sx * hw, sy * hh);
      ctx.lineTo(sx * (hw - arm), sy * hh);
      ctx.stroke();
    }
    ctx.shadowColor = "rgba(0,0,0,0.78)";
    ctx.fillStyle = theme.text;
    ctx.fillText(word, 0, 2);
  } else if (variant === "split") {
    const mid = Math.max(1, Math.floor(word.length * 0.5));
    const leftPart = word.slice(0, mid);
    const rightPart = word.slice(mid);
    ctx.font = `200 ${fontSize}px 'Segoe UI', 'Helvetica Neue', system-ui, sans-serif`;
    const lw = ctx.measureText(leftPart).width;
    ctx.font = `900 ${fontSize}px 'Segoe UI', 'Helvetica Neue', system-ui, sans-serif`;
    const rw = ctx.measureText(rightPart).width;
    const total = lw + rw;
    ctx.textAlign = "left";
    ctx.font = `200 ${fontSize}px 'Segoe UI', 'Helvetica Neue', system-ui, sans-serif`;
    ctx.fillStyle = theme.dimText;
    ctx.fillText(leftPart, -total * 0.5 - (1 - reveal) * 18, 0);
    ctx.font = `900 ${fontSize}px 'Segoe UI', 'Helvetica Neue', system-ui, sans-serif`;
    ctx.fillStyle = accent;
    ctx.fillText(rightPart, -total * 0.5 + lw + (1 - reveal) * 18, 0);
  } else if (variant === "elevate") {
    ctx.font = `900 ${fontSize}px 'Segoe UI', 'Helvetica Neue', system-ui, sans-serif`;
    const chars = word.split("");
    const widths = chars.map((ch) => ctx.measureText(ch).width);
    const total = widths.reduce((a, b) => a + b, 0);
    const liftIdx = item.target_index ?? Math.floor(chars.length / 2);
    let xCur = -total * 0.5;
    chars.forEach((ch, idx) => {
      const lift = idx === liftIdx ? -26 * reveal : 0;
      ctx.fillStyle = idx === liftIdx ? accent : theme.text;
      ctx.fillText(ch, xCur + widths[idx] * 0.5, lift);
      xCur += widths[idx];
    });
  } else {
    // `invisible` or default conceptual fade on target char
    ctx.font = `800 ${fontSize}px 'Segoe UI', 'Helvetica Neue', system-ui, sans-serif`;
    const targetCh = String(item.target_char || "i").toLowerCase();
    const chars = word.split("");
    const widths = chars.map((ch) => ctx.measureText(ch).width);
    const total = widths.reduce((a, b) => a + b, 0);
    let xCur = -total * 0.5;
    chars.forEach((ch, idx) => {
      const isTarget = ch.toLowerCase() === targetCh;
      ctx.save();
      ctx.globalAlpha = isTarget ? lerp(1.0, 0.16, reveal) : 1.0;
      ctx.fillStyle = isTarget ? accent : theme.text;
      ctx.fillText(ch, xCur + widths[idx] * 0.5, 0);
      ctx.restore();
      xCur += widths[idx];
    });
  }
  ctx.restore();
}

/**
 * Render one deterministic frame of the universal overlay engine from `timeline.json`,
 * optional Blender `anchors_2d.json`, and optional `voice_envelope.json`.
 */
export function renderUniversalOverlay(ctx, { W = 1080, H = 1920, t, timeline, anchors = null, envelope = null, transparent = true }) {
  const total = timeline.duration || 15.0;
  const themeName = resolveThemeName(timeline.theme);
  const theme = { ...OVERLAY_THEMES[themeName], ...(timeline.theme_overrides || {}) };
  const kw = timeline.keyword_events || {};

  ctx.clearRect(0, 0, W, H);
  if (!transparent) {
    ctx.fillStyle = theme.bgSolid || "#000000";
    ctx.fillRect(0, 0, W, H);
  }

  // Soft legibility scrims (subtle gradient fade, zero boxed containers)
  if (theme.scrimTop > 0) {
    const gTop = ctx.createLinearGradient(0, 0, 0, 360);
    gTop.addColorStop(0, `rgba(0, 0, 0, ${theme.scrimTop})`);
    gTop.addColorStop(1, "rgba(0, 0, 0, 0)");
    ctx.fillStyle = gTop;
    ctx.fillRect(0, 0, W, 360);
  }
  if (theme.scrimBot > 0) {
    const gBot = ctx.createLinearGradient(0, H - 640, 0, H);
    gBot.addColorStop(0, "rgba(0, 0, 0, 0)");
    gBot.addColorStop(0.55, `rgba(0, 0, 0, ${theme.scrimBot * 0.58})`);
    gBot.addColorStop(1, `rgba(0, 0, 0, ${theme.scrimBot})`);
    ctx.fillStyle = gBot;
    ctx.fillRect(0, H - 640, W, 640);
  }

  // Locate active beat
  let activeBeat = null;
  for (const b of timeline.beats || []) {
    if (t >= b.start && t <= b.end) {
      activeBeat = b;
      break;
    }
  }

  // Optional subtle deterministic camera physics on overlays
  const camCfg = timeline.camera_fx || null;
  ctx.save();
  if (camCfg && camCfg.enabled !== false) {
    const impacts = camCfg.impacts || Object.values(kw);
    const fx = sampleCameraFx(t, {
      handheld: camCfg.handheld ?? 0.25,
      impacts,
      impactStrength: camCfg.impact_strength ?? 7,
    });
    ctx.translate(W * 0.5 + fx.dx, H * 0.5 + fx.dy);
    ctx.rotate(fx.rot);
    ctx.scale(fx.scale, fx.scale);
    ctx.translate(-W * 0.5, -H * 0.5);
  }

  if (timeline.show_header !== false) {
    const tag = activeBeat?.tag || timeline.title || "";
    const accent = activeBeat?.accent || theme.accent;
    drawHeaderHud(ctx, W, t, total, tag, { accent, textColor: theme.text });
  }

  // Optional deterministic 60fps narrator character host
  if (timeline.character) {
    renderCharacterHost(ctx, timeline.character, t, envelope, activeBeat);
  }

  // Beat-scoped overlays (clean breathing beats simply pass `overlays: []`)
  const overlays = activeBeat?.overlays || [];
  for (const item of overlays) {
    const baseStart = item.anchor_event && kw[item.anchor_event] !== undefined ? kw[item.anchor_event] : activeBeat.start;
    const t0 = baseStart + (item.delay ?? 0.05);
    const t1 = item.end_offset !== undefined ? activeBeat.end + item.end_offset : activeBeat.end - 0.12;
    if (t < t0 || t > t1 + 0.25) continue;

    const fadeIn = smoothstep(t0, t0 + 0.26, t);
    const fadeOut = 1 - smoothstep(t1, t1 + 0.22, t);
    const p = fadeIn * fadeOut;
    if (p <= 0.01) continue;

    if (item.type === "anchor_callout") {
      const pt = item.anchor
        ? sampleAnchor2D(anchors, item.anchor, t, [item.target_x ?? 540, item.target_y ?? 760])
        : { x: item.target_x ?? 540, y: item.target_y ?? 760, visible: true };
      if (!pt.visible) continue;
      const lx = Math.max(SAFE_9_16.x0 + 40, Math.min(SAFE_9_16.x1 - 40, item.label_x ?? (pt.x < 500 ? pt.x + 170 : pt.x - 170)));
      const ly = Math.max(SAFE_9_16.y0 + 60, Math.min(SAFE_9_16.y1 - 240, item.label_y ?? pt.y - 160));
      drawCalloutArrow(ctx, pt.x, pt.y, lx, ly, item.label || "", p, {
        accent: item.accent || theme.accent,
        textColor: theme.text,
      });
    } else if (item.type === "stat_pill" || item.type === "stat_bracket") {
      drawStatPill(ctx, item.x ?? 501, item.y ?? 480, item.value || "", item.subtitle || "", p, {
        accent: item.accent || theme.gold,
        textColor: theme.text,
        width: item.width ?? 310,
        height: item.height ?? 112,
      });
    } else if (item.type === "gauge_meter") {
      drawGaugeMeter(ctx, item, p, theme);
    } else if (item.type === "split_compare") {
      drawSplitCompare(ctx, item, p, theme);
    } else if (item.type === "zoom_reticle") {
      const pt = item.anchor
        ? sampleAnchor2D(anchors, item.anchor, t, [item.x ?? 540, item.y ?? 860])
        : { x: item.x ?? 540, y: item.y ?? 860, visible: true };
      if (pt.visible) drawZoomReticle(ctx, pt.x, pt.y, item, p, theme);
    } else if (item.type === "xray_loupe") {
      const pt = item.anchor
        ? sampleAnchor2D(anchors, item.anchor, t, [item.x ?? 540, item.y ?? 860])
        : { x: item.x ?? 540, y: item.y ?? 860, visible: true };
      if (pt.visible) drawXrayLoupe(ctx, pt.x, pt.y, item, p, theme);
    } else if (item.type === "comment_hook") {
      drawCommentHook(ctx, item, p, theme);
    } else if (item.type === "paper_highlight") {
      drawPaperHighlight(ctx, item, p, theme);
    } else if (item.type === "wordography_title") {
      drawWordographyTitle(ctx, item, p, theme);
    } else if (item.type === "impact_ring") {
      const flash = Math.exp(-Math.max(0, t - t0) * 8.5);
      if (flash > 0.03) {
        const pt = item.anchor ? sampleAnchor2D(anchors, item.anchor, t, [540, 1000]) : { x: item.x ?? 540, y: item.y ?? 1000 };
        ctx.save();
        ctx.strokeStyle = item.color || `rgba(251, 146, 60, ${flash * 0.85})`;
        ctx.lineWidth = 6 * flash;
        ctx.beginPath();
        ctx.arc(pt.x, pt.y, 65 + (1 - flash) * 300, 0, Math.PI * 2);
        ctx.stroke();
        ctx.restore();
      }
    }
  }
  ctx.restore();

  // Captions (anti-pill `editorial-clean` / `wordography-bold` by default!)
  const capStyle = timeline.caption_style || theme.captionStyle || "editorial-clean";
  const isLightTheme = themeName === "ink-gallery";
  if (!activeBeat?.hide_captions && capStyle !== "none") {
    drawKineticCaptions(ctx, timeline.captions || [], t, {
      y: timeline.caption_y ?? 1375,
      fontSize: timeline.caption_size ?? 62,
      style: capStyle,
      pillBg: theme.pillBg,
      baseColor: theme.text,
      dimColor: theme.dimText,
      activeColor: theme.gold,
      emphasisColor: theme.danger,
      strokeColor: isLightTheme ? "transparent" : "rgba(0,0,0,0.85)",
      shadowColor: isLightTheme ? "transparent" : "rgba(0,0,0,0.78)",
      strokeWidth: isLightTheme ? 0 : null,
    });
  }
}
