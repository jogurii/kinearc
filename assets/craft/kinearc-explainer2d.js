/**
 * kinearc-explainer2d.js — Premium 60fps Coded 2D Editorial Vector & Neo-Brutalist UI Engine
 * Zero-dependency ES module for Mode 1 (`coded-2d-explainer`) & Mode 3 (`hybrid-face-coded`).
 *
 * Craft principles:
 *   - Warm architectural drafting paper (#F5F1E8) or deep blueprint slate (#0F1420)
 *   - Crisp 2.5px–3px ink strokes, layered optical shadows, zero chunky AI pill clutter
 *   - Smooth 0.55–0.65s organic transitions (never abrupt frantic cuts)
 *   - Charming 2D vector explainer host with deterministic 60fps lip-sync, blinks & gestures
 */

import { clamp01, easeOutCubic, easeInOutCubic, smoothstep, springProgress } from "./kinearc-gl3d.js";

export const EDITORIAL_PALETTE = {
  light: {
    bg: "#F5F1E8",
    bgWarm: "#EFE9DC",
    grid: "rgba(30, 41, 59, 0.068)",
    gridMajor: "rgba(30, 41, 59, 0.13)",
    ink: "#161B26",
    inkSoft: "#475569",
    inkMuted: "#64748B",
    cardBg: "#FFFDF9",
    cardChrome: "#EAE4D7",
    border: "#1E293B",
    accent: "#EA580C",
    accent2: "#0284C7",
    accent3: "#0D9488",
    danger: "#DC2626",
    gold: "#D97706",
    shadow: "rgba(15, 23, 42, 0.12)",
  },
  dark: {
    bg: "#0F1420",
    bgWarm: "#151C2C",
    grid: "rgba(148, 163, 184, 0.075)",
    gridMajor: "rgba(148, 163, 184, 0.15)",
    ink: "#F8FAFC",
    inkSoft: "#CBD5E1",
    inkMuted: "#94A3B8",
    cardBg: "#172033",
    cardChrome: "#1E293B",
    border: "#334155",
    accent: "#FB923C",
    accent2: "#38BDF8",
    accent3: "#2DD4BF",
    danger: "#F87171",
    gold: "#FBBF24",
    shadow: "rgba(2, 6, 23, 0.48)",
  },
};

export function roundRectPath(ctx, x, y, w, h, r) {
  const rr = Math.min(Math.max(0, r), w * 0.5, h * 0.5);
  ctx.beginPath();
  ctx.moveTo(x + rr, y);
  ctx.arcTo(x + w, y, x + w, y + h, rr);
  ctx.arcTo(x + w, y + h, x, y + h, rr);
  ctx.arcTo(x, y + h, x, y, rr);
  ctx.arcTo(x, y, x + w, y, rr);
  ctx.closePath();
}

/**
 * Deterministic scene transition blender (0.55–0.65s silky glide).
 */
export function sceneBlend(t, start, end, transDur = 0.6) {
  const dur = Math.max(0.1, end - start);
  const localT = t - start;
  const enter = easeOutCubic(clamp01(localT / transDur));
  const exit = 1 - easeInOutCubic(clamp01((t - (end - transDur * 0.72)) / (transDur * 0.85)));
  const active = t >= start - 0.05 && t <= end + transDur * 0.3;
  const alpha = active ? clamp01(Math.min(enter, exit)) : 0;
  return {
    active,
    localT,
    dur,
    progress: clamp01(localT / dur),
    enter,
    exit,
    alpha,
  };
}

/**
 * Sample deterministic 60fps voice envelope (`voice_envelope.json`) at time `t`.
 */
export function sampleEnvelope(env, t) {
  if (!env || !Array.isArray(env.frames) || env.frames.length === 0) {
    return { rms: 0, viseme: "rest" };
  }
  const fps = Number(env.fps || 60);
  const idx = Math.max(0, Math.min(env.frames.length - 1, Math.round(t * fps)));
  const f = env.frames[idx];
  return {
    rms: Number(f.rms ?? f.v ?? 0),
    viseme: String(f.viseme ?? f.m ?? "rest"),
  };
}

let _grainPatternLight = null;
let _grainPatternDark = null;

function _getPaperGrain(ctx, dark) {
  const cached = dark ? _grainPatternDark : _grainPatternLight;
  if (cached) return cached;
  if (typeof document === "undefined") return null;
  const tile = document.createElement("canvas");
  tile.width = 128;
  tile.height = 128;
  const tctx = tile.getContext("2d");
  // Deterministic PRNG for warm architectural paper texture
  let seed = dark ? 918273 : 133742;
  const rand = () => {
    seed = (seed * 1664525 + 1013904223) >>> 0;
    return seed / 4294967296;
  };
  for (let i = 0; i < 620; i++) {
    const px = Math.floor(rand() * 128);
    const py = Math.floor(rand() * 128);
    const a = (dark ? 0.025 : 0.03) * rand();
    tctx.fillStyle = dark ? `rgba(255,255,255,${a})` : `rgba(45,35,20,${a})`;
    tctx.fillRect(px, py, 1 + (rand() > 0.7 ? 1 : 0), 1);
  }
  const pat = ctx.createPattern(tile, "repeat");
  if (dark) _grainPatternDark = pat;
  else _grainPatternLight = pat;
  return pat;
}

/**
 * Tactile warm cream architectural graph paper or obsidian blueprint canvas.
 */
export function drawEditorialPaperBg(ctx, W, H, opts = {}) {
  const {
    dark = false,
    gridSize = 48,
    accent = null,
    scrollX = 0,
    scrollY = 0,
    showMarks = true,
  } = opts;
  const pal = dark ? EDITORIAL_PALETTE.dark : EDITORIAL_PALETTE.light;

  const grad = ctx.createRadialGradient(W * 0.5, H * 0.36, 80, W * 0.5, H * 0.5, H * 0.78);
  grad.addColorStop(0, pal.bg);
  grad.addColorStop(1, pal.bgWarm);
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, W, H);

  // Subtle ambient wash accent
  if (accent) {
    const glow = ctx.createRadialGradient(W * 0.5, H * 0.42, 40, W * 0.5, H * 0.42, W * 0.78);
    glow.addColorStop(0, accent);
    glow.addColorStop(1, "rgba(0,0,0,0)");
    ctx.save();
    ctx.globalAlpha = dark ? 0.14 : 0.08;
    ctx.fillStyle = glow;
    ctx.fillRect(0, 0, W, H);
    ctx.restore();
  }

  // Crisp drafting grid with subtle parallax scroll
  const ox = ((scrollX % gridSize) + gridSize) % gridSize;
  const oy = ((scrollY % gridSize) + gridSize) % gridSize;
  ctx.save();
  ctx.lineWidth = 1;
  for (let x = ox - gridSize; x <= W + gridSize; x += gridSize) {
    const isMajor = Math.round((x - ox) / gridSize) % 4 === 0;
    ctx.strokeStyle = isMajor ? pal.gridMajor : pal.grid;
    ctx.beginPath();
    ctx.moveTo(x, 0);
    ctx.lineTo(x, H);
    ctx.stroke();
  }
  for (let y = oy - gridSize; y <= H + gridSize; y += gridSize) {
    const isMajor = Math.round((y - oy) / gridSize) % 4 === 0;
    ctx.strokeStyle = isMajor ? pal.gridMajor : pal.grid;
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(W, y);
    ctx.stroke();
  }

  // Organic paper grain overlay
  const grain = _getPaperGrain(ctx, dark);
  if (grain) {
    ctx.fillStyle = grain;
    ctx.fillRect(0, 0, W, H);
  }

  // Subtle editorial registration crosshairs in corners of safe area
  if (showMarks) {
    ctx.strokeStyle = pal.gridMajor;
    ctx.lineWidth = 1.5;
    const pts = [
      [74, 218],
      [930, 218],
      [74, 1564],
      [930, 1564],
    ];
    for (const [cx, cy] of pts) {
      ctx.beginPath();
      ctx.moveTo(cx - 8, cy);
      ctx.lineTo(cx + 8, cy);
      ctx.moveTo(cx, cy - 8);
      ctx.lineTo(cx, cy + 8);
      ctx.stroke();
    }
  }
  ctx.restore();
}

/**
 * Clean magazine-style running header inside 9:16 safe zone (zero boxy pill clutter).
 */
export function drawEditorialHeader(ctx, opts = {}) {
  const {
    x = 84,
    y = 248,
    w = 836,
    kicker = "SAINS · FISIKA PARTIKEL",
    indexText = "01 / 06",
    progress = 0,
    dark = false,
    accent = "#EA580C",
  } = opts;
  const pal = dark ? EDITORIAL_PALETTE.dark : EDITORIAL_PALETTE.light;

  ctx.save();
  ctx.font = "800 22px 'Segoe UI', 'Inter', system-ui, sans-serif";
  ctx.fillStyle = pal.inkMuted;
  ctx.textAlign = "left";
  ctx.textBaseline = "middle";
  ctx.fillText(kicker.toUpperCase(), x, y);

  ctx.textAlign = "right";
  ctx.font = "700 22px 'Consolas', 'SF Mono', monospace";
  ctx.fillStyle = accent;
  ctx.fillText(indexText, x + w, y);

  // Hairline editorial rule + subtle progress fill
  const ry = y + 22;
  ctx.fillStyle = dark ? "rgba(148,163,184,0.22)" : "rgba(30,41,59,0.14)";
  ctx.fillRect(x, ry, w, 2);
  ctx.fillStyle = accent;
  ctx.fillRect(x, ry, w * clamp01(progress), 3);
  ctx.restore();
}

/**
 * Sleek Neo-Brutalist / macOS window frame for UI diagrams, simulations & code explainers.
 * Supports either text `lines` or a custom `drawBody(ctx, bx, by, bw, bh)` callback.
 */
export function drawMacWindow(ctx, opts = {}) {
  const {
    x = 86,
    y = 320,
    w = 830,
    h = 540,
    title = "SIMULATION.APP",
    headerTag = "",
    lines = [],
    accent = "#EA580C",
    progress = 1,
    dark = false,
    radius = 22,
    drawBody = null,
  } = opts;
  const pal = dark ? EDITORIAL_PALETTE.dark : EDITORIAL_PALETTE.light;
  const chromeH = 54;

  ctx.save();
  // Crisp Neo-Brutalist offset shadow + soft optical lift
  ctx.shadowColor = pal.shadow;
  ctx.shadowBlur = 32;
  ctx.shadowOffsetY = 14;
  roundRectPath(ctx, x, y, w, h, radius);
  ctx.fillStyle = pal.cardBg;
  ctx.fill();
  ctx.shadowColor = "transparent";

  // Hard editorial ink shadow offset (subtle tactile depth)
  roundRectPath(ctx, x + 7, y + 7, w, h, radius);
  ctx.fillStyle = dark ? "rgba(2, 6, 23, 0.55)" : "rgba(22, 27, 38, 0.14)";
  ctx.fill();

  // Main card surface
  roundRectPath(ctx, x, y, w, h, radius);
  ctx.fillStyle = pal.cardBg;
  ctx.fill();

  // Clip interior for header bar + custom body
  ctx.save();
  roundRectPath(ctx, x, y, w, h, radius);
  ctx.clip();

  // Window titlebar
  ctx.fillStyle = pal.cardChrome;
  ctx.fillRect(x, y, w, chromeH);
  ctx.fillStyle = dark ? "rgba(148,163,184,0.2)" : "rgba(30,41,59,0.16)";
  ctx.fillRect(x, y + chromeH - 1.5, w, 1.5);

  // Traffic lights
  const dots = ["#FF5F56", "#FFBD2E", "#27C93F"];
  for (let i = 0; i < 3; i++) {
    ctx.beginPath();
    ctx.arc(x + 28 + i * 24, y + chromeH * 0.5, 7, 0, Math.PI * 2);
    ctx.fillStyle = dots[i];
    ctx.fill();
    ctx.strokeStyle = "rgba(0,0,0,0.18)";
    ctx.lineWidth = 1;
    ctx.stroke();
  }

  // Window title
  ctx.font = "700 22px 'Consolas', 'SF Mono', monospace";
  ctx.fillStyle = pal.inkSoft;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(title, x + w * 0.5, y + chromeH * 0.5 + 1);

  // Optional right tag (plain colored monospace text, NO chunky pill)
  if (headerTag) {
    ctx.font = "800 20px 'Consolas', 'SF Mono', monospace";
    ctx.fillStyle = accent;
    ctx.textAlign = "right";
    ctx.fillText(headerTag, x + w - 24, y + chromeH * 0.5 + 1);
  }

  // Body content
  const bx = x + 28;
  const by = y + chromeH + 22;
  const bw = w - 56;
  const bh = h - chromeH - 42;

  if (typeof drawBody === "function") {
    drawBody(ctx, bx, by, bw, bh, pal);
  } else if (Array.isArray(lines) && lines.length > 0) {
    const shown = Math.max(1, Math.ceil(lines.length * clamp01(progress)));
    ctx.textAlign = "left";
    ctx.textBaseline = "top";
    for (let i = 0; i < Math.min(lines.length, shown); i++) {
      const lineP = clamp01((progress * lines.length) - i);
      const text = String(lines[i]);
      const isHighlight = text.startsWith(">") || text.startsWith("✓") || text.startsWith("★");
      ctx.save();
      ctx.globalAlpha = easeOutCubic(lineP);
      ctx.font = isHighlight
        ? "800 28px 'Segoe UI', 'Inter', system-ui, sans-serif"
        : "600 25px 'Consolas', 'SF Mono', monospace";
      ctx.fillStyle = isHighlight ? accent : pal.ink;
      ctx.fillText(text, bx, by + i * 48, bw);
      ctx.restore();
    }
  }

  ctx.restore();

  // Crisp outer ink border
  roundRectPath(ctx, x, y, w, h, radius);
  ctx.strokeStyle = pal.border;
  ctx.lineWidth = 2.5;
  ctx.stroke();
  ctx.restore();
}

/**
 * Editorial ink stamp (`0 PARTIKEL HILANG`, `TERVERIFIKASI`) with damped slam animation.
 */
export function drawEditorialStamp(ctx, opts = {}) {
  const {
    x = 500,
    y = 700,
    text = "TERVERIFIKASI",
    subtext = "",
    color = "#0D9488",
    rot = -0.09,
    progress = 1,
    bg = "rgba(255,253,249,0.92)",
  } = opts;
  if (progress <= 0.01) return;
  const p = clamp01(progress);
  const scale = 1.45 - 0.45 * easeOutCubic(p);

  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(rot);
  ctx.scale(scale, scale);
  ctx.globalAlpha = clamp01(p * 1.4);

  ctx.font = "900 34px 'Segoe UI', 'Inter', system-ui, sans-serif";
  const tw = Math.max(240, ctx.measureText(text).width + 58);
  const th = subtext ? 92 : 66;

  roundRectPath(ctx, -tw * 0.5, -th * 0.5, tw, th, 10);
  ctx.fillStyle = bg;
  ctx.fill();
  ctx.strokeStyle = color;
  ctx.lineWidth = 4;
  ctx.stroke();

  // Inner double border rule
  roundRectPath(ctx, -tw * 0.5 + 6, -th * 0.5 + 6, tw - 12, th - 12, 6);
  ctx.lineWidth = 1.6;
  ctx.stroke();

  ctx.fillStyle = color;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(text, 0, subtext ? -11 : 1);

  if (subtext) {
    ctx.font = "700 18px 'Consolas', 'SF Mono', monospace";
    ctx.fillText(subtext, 0, 21);
  }
  ctx.restore();
}

/**
 * Upgraded Pro 2D Illustrated Explainer Host (`drawProMascot2D`):
 *   - Crisp 3px ink editorial character (warm, human, charming — zero ugly 3D primitives!)
 *   - Deterministic 60fps lip-sync from `voice_envelope.json`
 *   - Natural periodic blinks, eyebrow expression, subtle torso breathing, gesturing hands
 *
 * Poses: "explaining" | "pointing" | "amazed" | "cool" | "curious" | "celebrate"
 */
export function drawProMascot2D(ctx, opts = {}) {
  const {
    x = 195,
    y = 1170,
    scale = 1.0,
    t = 0,
    envelope = null,
    pose = "explaining",
    dark = false,
    sweaterColor = "#D95D39",
    sweaterShade = "#B54626",
    lookDir = 1, // -1 left, 0 camera, 1 right/diagram
  } = opts;

  const env = sampleEnvelope(envelope, t);
  const rms = clamp01(env.rms * 1.65);
  const viseme = env.viseme || "rest";

  // Subtle natural breathing + gentle speaking bounce
  const breath = Math.sin(t * 2.4) * 3.0;
  const talkBob = rms * 4.5 * Math.sin(t * 14.0);
  const headTilt =
    (pose === "curious" ? -0.08 : pose === "amazed" ? 0.05 : pose === "cool" ? 0.04 : 0) +
    Math.sin(t * 1.7) * 0.028 +
    rms * 0.03 * Math.sin(t * 9.0);

  // Natural blink every ~3.9s
  const blinkPhase = (t + 0.8) % 3.9;
  const isBlinking = blinkPhase > 3.74 && blinkPhase < 3.88;

  const ink = "#1A1F2B";

  ctx.save();
  ctx.translate(x, y + breath);
  ctx.scale(scale, scale);

  // Soft ground shadow oval beneath bust
  ctx.save();
  ctx.fillStyle = dark ? "rgba(0,0,0,0.38)" : "rgba(15,23,42,0.12)";
  ctx.beginPath();
  ctx.ellipse(0, 126, 78, 15, 0, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();

  // ---- TORSO & SWEATER ----
  ctx.save();
  ctx.translate(0, 56 + talkBob * 0.25);

  // Sweater torso silhouette
  ctx.beginPath();
  ctx.moveTo(-64, 68);
  ctx.quadraticCurveTo(-68, -4, -36, -24);
  ctx.lineTo(36, -24);
  ctx.quadraticCurveTo(68, -4, 64, 68);
  ctx.closePath();
  ctx.fillStyle = sweaterColor;
  ctx.fill();

  // Subtle sweater side shadow for editorial depth
  ctx.beginPath();
  ctx.moveTo(18, -24);
  ctx.lineTo(36, -24);
  ctx.quadraticCurveTo(68, -4, 64, 68);
  ctx.lineTo(28, 68);
  ctx.quadraticCurveTo(32, 10, 18, -24);
  ctx.closePath();
  ctx.fillStyle = sweaterShade;
  ctx.fill();

  // Outer ink outline on torso
  ctx.beginPath();
  ctx.moveTo(-64, 68);
  ctx.quadraticCurveTo(-68, -4, -36, -24);
  ctx.lineTo(36, -24);
  ctx.quadraticCurveTo(68, -4, 64, 68);
  ctx.closePath();
  ctx.strokeStyle = ink;
  ctx.lineWidth = 3.2;
  ctx.lineJoin = "round";
  ctx.stroke();

  // Crisp white shirt collar peeking out
  ctx.beginPath();
  ctx.moveTo(-22, -25);
  ctx.lineTo(0, -4);
  ctx.lineTo(22, -25);
  ctx.closePath();
  ctx.fillStyle = "#FFFDF9";
  ctx.fill();
  ctx.strokeStyle = ink;
  ctx.lineWidth = 2.5;
  ctx.stroke();

  // Tiny podcast clip-on lapel mic (creator detail!)
  ctx.fillStyle = "#1E293B";
  roundRectPath(ctx, -18, 6, 10, 16, 4);
  ctx.fill();
  ctx.fillStyle = "#38BDF8";
  ctx.beginPath();
  ctx.arc(-13, 10, 2.2, 0, Math.PI * 2);
  ctx.fill();

  // ---- GESTURING ARMS / HANDS ----
  const gestureWave = Math.sin(t * 4.2) * (0.4 + rms * 0.9);
  // Right hand (viewer's right, pointing up toward diagram when explaining/pointing)
  ctx.save();
  if (pose === "pointing" || pose === "explaining" || pose === "celebrate") {
    const raiseY = pose === "pointing" ? -42 : pose === "celebrate" ? -52 : -18;
    const armX = pose === "pointing" ? 68 : 62;
    ctx.translate(armX, raiseY + gestureWave * 8);
    ctx.rotate((pose === "pointing" ? -0.35 : -0.15) + gestureWave * 0.08);
    // Palm / pointing hand
    ctx.fillStyle = "#F5C9A8";
    ctx.strokeStyle = ink;
    ctx.lineWidth = 2.8;
    ctx.beginPath();
    ctx.arc(0, 0, 15, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    // Index pointer finger
    if (pose === "pointing") {
      roundRectPath(ctx, -5, -30, 10, 22, 5);
      ctx.fill();
      ctx.stroke();
    } else if (pose === "celebrate") {
      // Peace/cheer fingers
      roundRectPath(ctx, -9, -28, 8, 20, 4);
      ctx.fill();
      ctx.stroke();
      roundRectPath(ctx, 2, -28, 8, 20, 4);
      ctx.fill();
      ctx.stroke();
    }
  } else if (pose === "curious") {
    // Hand near chin thinking
    ctx.translate(34, -36 + Math.sin(t * 2.5) * 3);
    ctx.fillStyle = "#F5C9A8";
    ctx.strokeStyle = ink;
    ctx.lineWidth = 2.6;
    ctx.beginPath();
    ctx.arc(0, 0, 13, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
  }
  ctx.restore();
  ctx.restore();

  // ---- NECK ----
  ctx.fillStyle = "#E7B490";
  ctx.strokeStyle = ink;
  ctx.lineWidth = 3;
  roundRectPath(ctx, -14, 14, 28, 28, 10);
  ctx.fill();
  ctx.stroke();

  // ---- HEAD ----
  ctx.save();
  ctx.translate(0, -34 + talkBob * 0.45);
  ctx.rotate(headTilt);

  // Back hair layer
  ctx.fillStyle = "#1E2433";
  ctx.beginPath();
  ctx.ellipse(0, -14, 62, 58, 0, Math.PI, Math.PI * 2);
  ctx.fill();

  // Ears
  for (const dir of [-1, 1]) {
    ctx.beginPath();
    ctx.arc(dir * 52, 4, 12, 0, Math.PI * 2);
    ctx.fillStyle = "#F0BE99";
    ctx.fill();
    ctx.strokeStyle = ink;
    ctx.lineWidth = 2.8;
    ctx.stroke();
  }

  // Face oval (warm editorial skin)
  ctx.beginPath();
  ctx.ellipse(0, 0, 52, 57, 0, 0, Math.PI * 2);
  ctx.fillStyle = "#F7CEB0";
  ctx.fill();

  // Subtle right-side chin shading
  ctx.save();
  ctx.beginPath();
  ctx.ellipse(0, 0, 52, 57, 0, 0, Math.PI * 2);
  ctx.clip();
  ctx.fillStyle = "rgba(210, 132, 92, 0.22)";
  ctx.beginPath();
  ctx.ellipse(38, 12, 34, 60, 0, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();

  // Crisp face outline
  ctx.beginPath();
  ctx.ellipse(0, 0, 52, 57, 0, 0, Math.PI * 2);
  ctx.strokeStyle = ink;
  ctx.lineWidth = 3.2;
  ctx.stroke();

  // Soft warm blush cheeks
  ctx.fillStyle = "rgba(244, 114, 102, 0.26)";
  ctx.beginPath();
  ctx.ellipse(-28, 16, 11, 6, 0, 0, Math.PI * 2);
  ctx.ellipse(28, 16, 11, 6, 0, 0, Math.PI * 2);
  ctx.fill();

  // Stylish swoosh front hair
  ctx.beginPath();
  ctx.moveTo(-54, -8);
  ctx.quadraticCurveTo(-56, -58, -4, -64);
  ctx.quadraticCurveTo(44, -66, 56, -24);
  ctx.quadraticCurveTo(54, -2, 44, -6);
  ctx.quadraticCurveTo(32, -32, 10, -28);
  ctx.quadraticCurveTo(-18, -24, -40, -6);
  ctx.closePath();
  ctx.fillStyle = "#1E2433";
  ctx.fill();
  ctx.strokeStyle = ink;
  ctx.lineWidth = 3;
  ctx.stroke();

  // Hair highlight curve
  ctx.beginPath();
  ctx.moveTo(-26, -48);
  ctx.quadraticCurveTo(4, -55, 26, -42);
  ctx.strokeStyle = "rgba(148, 163, 184, 0.38)";
  ctx.lineWidth = 3.2;
  ctx.lineCap = "round";
  ctx.stroke();

  // ---- EYES + ROUND EDITORIAL GLASSES ----
  const gx = lookDir * 3.5;
  const gy = pose === "amazed" ? -1.5 : 0;

  // Eyebrows
  const browLift = pose === "amazed" ? -6 : pose === "curious" ? -4 : rms * -2.5;
  ctx.strokeStyle = "#1E2433";
  ctx.lineWidth = 3.4;
  ctx.lineCap = "round";
  // Left brow
  ctx.beginPath();
  ctx.moveTo(-30, -18 + browLift);
  ctx.quadraticCurveTo(-19, -23 + browLift, -9, -18 + browLift);
  ctx.stroke();
  // Right brow (slightly raised on curious)
  const rLift = pose === "curious" ? browLift - 4 : browLift;
  ctx.beginPath();
  ctx.moveTo(9, -18 + rLift);
  ctx.quadraticCurveTo(19, -23 + rLift, 30, -18 + rLift);
  ctx.stroke();

  // Pupils / blink
  for (const ex of [-19, 19]) {
    if (isBlinking) {
      ctx.strokeStyle = ink;
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.moveTo(ex - 7, 0);
      ctx.quadraticCurveTo(ex, 4, ex + 7, 0);
      ctx.stroke();
    } else {
      // Crisp sclera
      ctx.fillStyle = "#FFFFFF";
      ctx.beginPath();
      ctx.ellipse(ex, -1, 8.5, pose === "amazed" ? 9.5 : 8, 0, 0, Math.PI * 2);
      ctx.fill();
      // Pupil
      ctx.fillStyle = "#161B26";
      ctx.beginPath();
      ctx.arc(ex + gx * 0.55, -1 + gy, 4.6, 0, Math.PI * 2);
      ctx.fill();
      // Catchlight glint
      ctx.fillStyle = "#FFFFFF";
      ctx.beginPath();
      ctx.arc(ex + gx * 0.55 + 1.8, -3 + gy, 1.8, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  // Thin round tortoiseshell/charcoal glasses
  ctx.strokeStyle = "#1E293B";
  ctx.lineWidth = 2.6;
  ctx.beginPath();
  ctx.arc(-19, -1, 15.5, 0, Math.PI * 2);
  ctx.stroke();
  ctx.beginPath();
  ctx.arc(19, -1, 15.5, 0, Math.PI * 2);
  ctx.stroke();
  // Bridge
  ctx.beginPath();
  ctx.moveTo(-3.5, -1);
  ctx.quadraticCurveTo(0, -4, 3.5, -1);
  ctx.stroke();
  // Subtle glass reflection glint
  ctx.strokeStyle = "rgba(255,255,255,0.45)";
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(-27, -9);
  ctx.lineTo(-22, -13);
  ctx.moveTo(11, -9);
  ctx.lineTo(16, -13);
  ctx.stroke();

  // Delicate editorial nose
  ctx.strokeStyle = "#C58963";
  ctx.lineWidth = 2.4;
  ctx.beginPath();
  ctx.moveTo(0, 4);
  ctx.quadraticCurveTo(4, 11, -1, 13);
  ctx.stroke();

  // ---- DETERMINISTIC 60FPS LIP-SYNC MOUTH ----
  const my = 27;
  const openAmt = clamp01(rms * 1.15);
  ctx.strokeStyle = ink;
  ctx.lineWidth = 2.8;
  ctx.lineCap = "round";

  if (viseme === "rest" || viseme === "mbp" || openAmt < 0.08) {
    // Warm human smile at rest / closed consonant
    ctx.beginPath();
    if (pose === "curious") {
      ctx.moveTo(-10, my + 1);
      ctx.quadraticCurveTo(0, my - 1, 10, my + 2);
    } else {
      ctx.moveTo(-12, my - 1);
      ctx.quadraticCurveTo(0, my + 8, 13, my - 2);
    }
    ctx.stroke();
  } else if (viseme === "oo") {
    const r = 5.5 + openAmt * 5.5;
    ctx.fillStyle = "#5B1E28";
    ctx.beginPath();
    ctx.ellipse(0, my + 2, r * 0.85, r, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
  } else if (viseme === "ee" || viseme === "fv") {
    const wM = 13 + openAmt * 4;
    const hM = 4 + openAmt * 4.5;
    ctx.fillStyle = "#5B1E28";
    ctx.beginPath();
    ctx.ellipse(0, my + 2, wM, hM, 0, 0, Math.PI * 2);
    ctx.fill();
    // Crisp top teeth line
    ctx.fillStyle = "#FFFFFF";
    ctx.fillRect(-wM * 0.65, my + 2 - hM + 1.2, wM * 1.3, 3.2);
    ctx.stroke();
  } else {
    // Open vowel ("aa")
    const wM = 11 + openAmt * 5;
    const hM = 5 + openAmt * 9;
    ctx.fillStyle = "#5B1E28";
    ctx.beginPath();
    ctx.ellipse(0, my + 3, wM, hM, 0, 0, Math.PI * 2);
    ctx.fill();
    // Soft tongue hint
    ctx.fillStyle = "#E16B79";
    ctx.beginPath();
    ctx.ellipse(0, my + 3 + hM * 0.45, wM * 0.55, hM * 0.35, 0, 0, Math.PI * 2);
    ctx.fill();
    // Top teeth hint
    ctx.fillStyle = "#FFFFFF";
    ctx.fillRect(-wM * 0.55, my + 3 - hM + 1, wM * 1.1, 3);
    ctx.stroke();
  }

  ctx.restore();
  ctx.restore();
}
