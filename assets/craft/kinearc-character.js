/**
 * kinearc-character.js — Deterministic 60fps Audio-Driven Character Explainer Engine.
 *
 * Renders consistent, expressive narrator characters driven strictly by `t` + `voice_envelope.json`:
 *   - `ink-stick`       : Minimalist hand-drawn ink stick-figure explainer (12fps organic line-boil)
 *   - `editorial-mascot`: Clean geometric editorial narrator (Kurzgesagt / Swiss flat vector craft)
 *   - `talking-object`  : Expressive talking everyday prop (lightbulb, gear, brain, shield, coin)
 *   - `halftone-host`   : Tohid Golkar-inspired monochrome halftone dot-matrix editorial narrator
 *
 * Zero external dependencies. 100% deterministic under `window.kinearc.seek(t)`.
 */

import { clamp01, lerp, springProgress } from "./kinearc-gl3d.js";

function hash1(n) {
  const x = Math.sin(n * 127.1 + 311.7) * 43758.5453;
  return x - Math.floor(x);
}

/**
 * Sample deterministic amplitude (`0..1`) and mouth viseme (`rest|aa|ee|oh|fv|mbp`) at time `t`.
 */
export function sampleVoiceEnvelope(envelope, t) {
  if (!envelope || !Array.isArray(envelope.amp) || envelope.amp.length === 0) {
    // Fallback procedural subtle speech cadence when envelope is omitted
    const wave = Math.max(0, Math.sin(t * 14.5) * 0.5 + Math.sin(t * 7.2) * 0.35 + 0.15);
    return { amp: wave * 0.55, viseme: wave > 0.35 ? "aa" : "ee" };
  }
  const fps = envelope.fps || 60;
  const idx = Math.max(0, Math.min(envelope.amp.length - 1, Math.round(t * fps)));
  const amp = Number(envelope.amp[idx]) || 0;
  const viseme = (envelope.viseme && envelope.viseme[idx]) || (amp < 0.06 ? "rest" : "aa");
  return { amp, viseme };
}

function getBlinkAmount(t, seed = 1) {
  const cycle = 3.4 + (seed % 3) * 0.55;
  const local = (t + seed * 0.7) % cycle;
  if (local < 0.13) {
    return Math.sin((local / 0.13) * Math.PI);
  }
  return 0;
}

function drawMouth(ctx, x, y, scale, viseme, amp, strokeColor, fillColor) {
  ctx.save();
  ctx.translate(x, y);
  const open = clamp01(amp * 1.15);
  ctx.strokeStyle = strokeColor;
  ctx.fillStyle = fillColor;
  ctx.lineWidth = Math.max(2.5, 3.6 * scale);
  ctx.lineCap = "round";
  ctx.lineJoin = "round";

  if (viseme === "rest" || open < 0.08) {
    ctx.beginPath();
    ctx.moveTo(-12 * scale, 0);
    ctx.quadraticCurveTo(0, 3 * scale, 12 * scale, 0);
    ctx.stroke();
  } else if (viseme === "mbp") {
    ctx.beginPath();
    ctx.moveTo(-13 * scale, 1 * scale);
    ctx.lineTo(13 * scale, 1 * scale);
    ctx.stroke();
  } else if (viseme === "oh") {
    const rx = (6 + 5 * open) * scale;
    const ry = (7 + 7 * open) * scale;
    ctx.beginPath();
    ctx.ellipse(0, 2 * scale, rx, ry, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
  } else if (viseme === "ee") {
    const rw = (14 + 4 * open) * scale;
    const rh = (4 + 4 * open) * scale;
    ctx.beginPath();
    ctx.ellipse(0, 1 * scale, rw, rh, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
  } else if (viseme === "fv") {
    ctx.beginPath();
    ctx.moveTo(-12 * scale, -1 * scale);
    ctx.lineTo(12 * scale, -1 * scale);
    ctx.quadraticCurveTo(0, (7 + 5 * open) * scale, -12 * scale, -1 * scale);
    ctx.fill();
    ctx.stroke();
  } else {
    // "aa" expressive open mouth
    const rw = (12 + 5 * open) * scale;
    const rh = (5 + 11 * open) * scale;
    ctx.beginPath();
    ctx.moveTo(-rw, -2 * scale);
    ctx.lineTo(rw, -2 * scale);
    ctx.quadraticCurveTo(0, rh * 1.45, -rw, -2 * scale);
    ctx.fill();
    ctx.stroke();
  }
  ctx.restore();
}

function drawInkStick(ctx, cfg, t, amp, viseme, pose) {
  const boilStep = Math.floor(t * 12); // authentic 12fps hand-drawn ink boil
  const jx = (k) => (hash1(boilStep * 13 + k) - 0.5) * 2.4;
  const jy = (k) => (hash1(boilStep * 29 + k) - 0.5) * 2.4;

  const ink = cfg.ink || "#f8fafc";
  const accent = cfg.accent || "#e11d48";
  const bgFill = cfg.headFill || "rgba(15, 23, 42, 0.88)";
  const breath = Math.sin(t * 2.4) * 3;
  const talkBob = amp * 5.5;
  const blink = getBlinkAmount(t, 2);

  ctx.save();
  ctx.translate(0, breath - talkBob);
  ctx.strokeStyle = ink;
  ctx.lineWidth = 6.5;
  ctx.lineCap = "round";
  ctx.lineJoin = "round";

  // Body torso
  ctx.beginPath();
  ctx.moveTo(jx(1), 42 + jy(1));
  ctx.quadraticCurveTo(jx(2) * 2, 110, jx(3), 175 + jy(3));
  ctx.stroke();

  // Expressive arms per pose
  const armWave = Math.sin(t * 5.2) * (6 + amp * 16);
  let lElbow = [-52, 95], lHand = [-78, 138 + armWave * 0.4];
  let rElbow = [54, 95], rHand = [82, 132 - armWave * 0.4];
  if (pose === "point_up") {
    rElbow = [52, 72];
    rHand = [68, -28 + armWave * 0.35];
  } else if (pose === "point_left") {
    lElbow = [-64, 82];
    lHand = [-128, 52 + armWave * 0.3];
  } else if (pose === "shock") {
    lElbow = [-62, 65];
    lHand = [-52, 8 + armWave * 0.2];
    rElbow = [62, 65];
    rHand = [52, 8 - armWave * 0.2];
  } else if (pose === "explain") {
    lElbow = [-58, 92];
    lHand = [-92, 68 + armWave * 0.55];
    rElbow = [58, 92];
    rHand = [92, 64 - armWave * 0.55];
  } else if (pose === "think") {
    rElbow = [48, 96];
    rHand = [16, 36];
  } else if (pose === "celebrate") {
    lElbow = [-68, 58];
    lHand = [-96, -18 + armWave * 0.5];
    rElbow = [68, 58];
    rHand = [96, -18 - armWave * 0.5];
  }

  ctx.beginPath();
  ctx.moveTo(0, 68);
  ctx.quadraticCurveTo(lElbow[0] + jx(4), lElbow[1] + jy(4), lHand[0] + jx(5), lHand[1] + jy(5));
  ctx.moveTo(0, 68);
  ctx.quadraticCurveTo(rElbow[0] + jx(6), rElbow[1] + jy(6), rHand[0] + jx(7), rHand[1] + jy(7));
  ctx.stroke();

  // Legs
  ctx.beginPath();
  ctx.moveTo(0, 175);
  ctx.lineTo(-34 + jx(8), 245);
  ctx.moveTo(0, 175);
  ctx.lineTo(34 + jx(9), 245);
  ctx.stroke();

  // Head circle (clean hand-drawn wobble)
  ctx.beginPath();
  ctx.ellipse(jx(10), -12 + jy(10), 48, 50, Math.sin(t * 2.1) * 0.04, 0, Math.PI * 2);
  ctx.fillStyle = bgFill;
  ctx.fill();
  ctx.stroke();

  // Eyes & expressive brows
  const eyeScaleY = Math.max(0.12, 1 - blink * 0.92);
  const browLift = pose === "shock" ? -11 : pose === "think" ? -4 : -amp * 4;
  ctx.fillStyle = ink;
  for (const ex of [-16, 16]) {
    ctx.save();
    ctx.translate(ex, -20);
    ctx.scale(1, eyeScaleY);
    ctx.beginPath();
    ctx.arc(0, 0, pose === "shock" ? 6.5 : 5, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();

    ctx.beginPath();
    ctx.lineWidth = 4;
    const tilt = pose === "think" && ex > 0 ? -5 : 0;
    ctx.moveTo(ex - 10, -34 + browLift + tilt);
    ctx.lineTo(ex + 10, -34 + browLift - tilt);
    ctx.stroke();
  }

  // Accent spark lines on shock/celebrate
  if (pose === "shock" || pose === "celebrate") {
    ctx.strokeStyle = accent;
    ctx.lineWidth = 4;
    for (let k = -1; k <= 1; k++) {
      const ang = -Math.PI * 0.5 + k * 0.42;
      ctx.beginPath();
      ctx.moveTo(Math.cos(ang) * 62, -12 + Math.sin(ang) * 62);
      ctx.lineTo(Math.cos(ang) * 82, -12 + Math.sin(ang) * 82);
      ctx.stroke();
    }
  }

  drawMouth(ctx, 0, 10, 1.0, viseme, amp, ink, accent);
  ctx.restore();
}

function drawEditorialMascot(ctx, cfg, t, amp, viseme, pose) {
  const primary = cfg.primary || "#1e293b";
  const coat = cfg.accent || "#9E2F20"; // Tohid terracotta default
  const skin = cfg.skin || "#f1f5f9";
  const ink = cfg.ink || "#0f172a";
  const breath = Math.sin(t * 2.2) * 3;
  const talkNod = Math.sin(t * 7.5) * amp * 0.06;
  const blink = getBlinkAmount(t, 5);

  ctx.save();
  ctx.translate(0, breath);

  // Geometric shoulder silhouette (clean Swiss editorial bust)
  ctx.beginPath();
  ctx.moveTo(-78, 175);
  ctx.quadraticCurveTo(-76, 80, -32, 62);
  ctx.lineTo(32, 62);
  ctx.quadraticCurveTo(76, 80, 78, 175);
  ctx.closePath();
  ctx.fillStyle = primary;
  ctx.fill();

  // Sharp architectural lapel / collar accent
  ctx.beginPath();
  ctx.moveTo(-26, 62);
  ctx.lineTo(0, 114);
  ctx.lineTo(26, 62);
  ctx.closePath();
  ctx.fillStyle = coat;
  ctx.fill();

  // Expressive pointing arm on right
  if (pose === "point_up" || pose === "explain" || pose === "celebrate") {
    const lift = pose === "point_up" ? -42 : pose === "celebrate" ? -56 : 12;
    const sway = Math.sin(t * 5.0) * (4 + amp * 12);
    ctx.strokeStyle = coat;
    ctx.lineWidth = 18;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.moveTo(58, 104);
    ctx.quadraticCurveTo(96, 82, 92, lift + sway);
    ctx.stroke();
    ctx.fillStyle = skin;
    ctx.beginPath();
    ctx.arc(92, lift + sway, 13, 0, Math.PI * 2);
    ctx.fill();
  }

  // Head
  ctx.save();
  ctx.translate(0, -10 - amp * 4);
  ctx.rotate(talkNod);
  ctx.fillStyle = skin;
  ctx.beginPath();
  ctx.roundRect(-48, -56, 96, 108, 42);
  ctx.fill();

  // Minimalist geometric cap / hair silhouette
  ctx.fillStyle = primary;
  ctx.beginPath();
  ctx.arc(0, -26, 49, Math.PI, Math.PI * 2);
  ctx.fill();

  // Crisp editorial eyes
  const eyeY = Math.max(0.1, 1 - blink * 0.92);
  ctx.fillStyle = ink;
  for (const ex of [-17, 17]) {
    ctx.save();
    ctx.translate(ex, -8);
    ctx.scale(1, eyeY);
    ctx.beginPath();
    ctx.arc(0, 0, pose === "shock" ? 7 : 5.5, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }
  drawMouth(ctx, 0, 22, 0.95, viseme, amp, ink, coat);
  ctx.restore();

  ctx.restore();
}

function drawTalkingObject(ctx, cfg, t, amp, viseme, pose) {
  const kind = cfg.object || "bulb";
  const accent = cfg.accent || "#f59e0b";
  const ink = cfg.ink || "#0f172a";
  const squashX = 1 + amp * 0.08;
  const squashY = 1 - amp * 0.05;
  const blink = getBlinkAmount(t, 7);

  ctx.save();
  ctx.translate(0, Math.sin(t * 3.1) * 5 - amp * 8);
  ctx.scale(squashX, squashY);

  if (kind === "gear") {
    ctx.fillStyle = accent;
    ctx.beginPath();
    const teeth = 10;
    for (let i = 0; i < teeth * 2; i++) {
      const ang = (i / (teeth * 2)) * Math.PI * 2 + t * 0.35;
      const r = i % 2 === 0 ? 74 : 58;
      if (i === 0) ctx.moveTo(Math.cos(ang) * r, Math.sin(ang) * r);
      else ctx.lineTo(Math.cos(ang) * r, Math.sin(ang) * r);
    }
    ctx.closePath();
    ctx.fill();
  } else {
    // Clean geometric glowing emblem / lightbulb body
    ctx.fillStyle = accent;
    ctx.beginPath();
    ctx.arc(0, -10, 66, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = "#334155";
    ctx.fillRect(-26, 48, 52, 26);
    ctx.fillStyle = "#64748b";
    ctx.fillRect(-20, 74, 40, 12);
  }

  const eyeY = Math.max(0.12, 1 - blink * 0.92);
  ctx.fillStyle = ink;
  for (const ex of [-20, 20]) {
    ctx.save();
    ctx.translate(ex, -20);
    ctx.scale(1, eyeY);
    ctx.beginPath();
    ctx.arc(0, 0, pose === "shock" ? 8 : 6, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }
  drawMouth(ctx, 0, 10, 1.05, viseme, amp, ink, "#ffffff");
  ctx.restore();
}

function drawHalftoneHost(ctx, cfg, t, amp, viseme, pose) {
  // Directly inspired by Tohid Golkar's halftone dot-matrix monochrome portrait reel
  const accent = cfg.accent || "#9E2F20";
  const dotColor = cfg.ink || "#f8fafc";
  const breath = Math.sin(t * 2.0) * 2.5;
  const pulse = 1 + amp * 0.18;

  ctx.save();
  ctx.translate(0, breath);

  // Architectural open-corner bracket framing behind the host (TO/GO square motif)
  const b = 96;
  const corner = 24;
  ctx.strokeStyle = "rgba(255,255,255,0.28)";
  ctx.lineWidth = 2;
  const corners = [
    [-b, -b, 1, 1],
    [b, -b, -1, 1],
    [-b, b, 1, -1],
    [b, b, -1, -1],
  ];
  for (const [cx, cy, sx, sy] of corners) {
    ctx.beginPath();
    ctx.moveTo(cx, cy + sy * corner);
    ctx.lineTo(cx, cy);
    ctx.lineTo(cx + sx * corner, cy);
    ctx.stroke();
  }

  // Procedural monochrome halftone dot-matrix silhouette of a minimalist narrator head & shoulders
  const step = 11;
  for (let gx = -84; gx <= 84; gx += step) {
    for (let gy = -84; gy <= 84; gy += step) {
      const inHead = (gx * gx) / (46 * 46) + ((gy + 16) * (gy + 16)) / (54 * 54) <= 1.0;
      const inShoulders = gy > 32 && Math.abs(gx) < 78 - (gy - 32) * 0.12 && ((gx * gx) / (78 * 78) + ((gy - 92) * (gy - 92)) / (66 * 66) <= 1.05);
      if (!inHead && !inShoulders) continue;

      // Chiaroscuro directional key light from top-left -> fade smoothly into void on right
      const light = clamp01(0.75 - gx / 120 - gy / 240);
      const r = (1.6 + 2.8 * light) * (inHead ? pulse : 1.0);
      ctx.fillStyle = dotColor;
      ctx.globalAlpha = 0.25 + 0.72 * light;
      ctx.beginPath();
      ctx.arc(gx, gy, r, 0, Math.PI * 2);
      ctx.fill();
    }
  }
  ctx.globalAlpha = 1;

  // Single surgical red/terracotta accent voice waveform bar below chin (minimal editorial signal)
  const bars = 7;
  ctx.fillStyle = accent;
  for (let i = 0; i < bars; i++) {
    const centerWeight = 1 - Math.abs(i - 3) / 3.6;
    const h = 4 + (amp * 28 + Math.sin(t * 18 + i * 1.1) * amp * 8) * centerWeight;
    ctx.fillRect(-30 + i * 10, 44 - h * 0.5, 4, Math.max(3, h));
  }

  // Subtle lip-sync cue inside head when speaking strongly
  if (pose === "shock") {
    ctx.strokeStyle = accent;
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    ctx.arc(0, -16, 58 + amp * 8, 0, Math.PI * 2);
    ctx.stroke();
  }
  ctx.restore();
}

/**
 * Render the configured narrator character into Canvas2D at time `t`.
 */
export function renderCharacterHost(ctx, cfg, t, envelope = null, activeBeat = null) {
  if (!cfg || cfg.enabled === false) return;
  const style = cfg.style || "ink-stick";
  const x = activeBeat?.character_x ?? cfg.x ?? 810;
  const y = activeBeat?.character_y ?? cfg.y ?? 1080;
  const scale = activeBeat?.character_scale ?? cfg.scale ?? 1.0;
  const pose = activeBeat?.character_pose || cfg.pose || "explain";
  const enter = springProgress(t - (cfg.enter_t ?? 0), { duration: 0.45, damping: 15, stiffness: 220 });
  const { amp, viseme } = sampleVoiceEnvelope(envelope, t);

  ctx.save();
  ctx.translate(x, y);
  ctx.scale(scale * (0.85 + 0.15 * enter), scale * (0.85 + 0.15 * enter));
  ctx.globalAlpha = clamp01(enter * 1.4);

  if (style === "editorial-mascot") {
    drawEditorialMascot(ctx, cfg, t, amp, viseme, pose);
  } else if (style === "talking-object") {
    drawTalkingObject(ctx, cfg, t, amp, viseme, pose);
  } else if (style === "halftone-host") {
    drawHalftoneHost(ctx, cfg, t, amp, viseme, pose);
  } else {
    drawInkStick(ctx, cfg, t, amp, viseme, pose);
  }
  ctx.restore();
}
