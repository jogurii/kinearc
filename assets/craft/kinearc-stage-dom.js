/**
 * kinearc-stage-dom.js — Anti-Slop HTML/CSS + SVG Editorial Motion & Real-Asset Puppet Kit
 * Zero external npm dependencies. Runs deterministically under Chromium (`window.kinearc.seek(t)`).
 *
 * Why DOM + SVG + Real Assets beats primitive Canvas2D drawing:
 *   - Subpixel Chromium typography (editorial display/sans/mono stacks instead of raw `ctx.fillText`)
 *   - Real PNG/SVG illustrations & clean cutouts animated with 60fps lip-sync, blinks & parallax
 *   - Razor-sharp scalable SVG charts, route paths, exploded callout lines & grain overlays
 *   - Zero neon glow spam, zero clunky pill boxes, strict 9:16 & 16:9 safe-zone alignment
 */

import { clamp01, easeOutCubic, easeInOutCubic, springProgress } from "./kinearc-gl3d.js";

export const EDITORIAL_THEMES = {
  "editorial-light": {
    bg: "#F6F2EA",
    bgAlt: "#ECE6DA",
    surface: "#FFFDF9",
    ink: "#141821",
    inkSoft: "#475569",
    inkMuted: "#64748B",
    rule: "rgba(20, 24, 33, 0.14)",
    accent: "#D94E1F",
    accent2: "#0F766E",
    shadow: "0 20px 50px rgba(20, 24, 33, 0.11)",
  },
  "editorial-dark": {
    bg: "#0E1117",
    bgAlt: "#141923",
    surface: "#181E2B",
    ink: "#F8FAFC",
    inkSoft: "#CBD5E1",
    inkMuted: "#94A3B8",
    rule: "rgba(248, 250, 252, 0.13)",
    accent: "#F59E0B",
    accent2: "#38BDF8",
    shadow: "0 24px 60px rgba(0, 0, 0, 0.45)",
  },
  "swiss-mono": {
    bg: "#F4F4F0",
    bgAlt: "#E8E8E2",
    surface: "#FFFFFF",
    ink: "#111111",
    inkSoft: "#3F3F46",
    inkMuted: "#71717A",
    rule: "rgba(17, 17, 17, 0.16)",
    accent: "#DC2626",
    accent2: "#111111",
    shadow: "0 16px 40px rgba(0, 0, 0, 0.08)",
  },
};

/**
 * Sample deterministic 60fps voice envelope (`voice_envelope.json`) at time `t`.
 */
export function sampleVoiceEnvelope(env, t) {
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

/**
 * Compute smooth organic scene transition weights (`0.55–0.65s` cubic glide).
 */
export function sceneProgress(t, start, end, transDur = 0.6) {
  const dur = Math.max(0.1, end - start);
  const localT = t - start;
  const enter = easeOutCubic(clamp01(localT / transDur));
  const exit = 1 - easeInOutCubic(clamp01((t - (end - transDur * 0.72)) / (transDur * 0.85)));
  const active = t >= start - 0.05 && t <= end + transDur * 0.3;
  return {
    active,
    localT,
    dur,
    progress: clamp01(localT / dur),
    enter,
    exit,
    opacity: active ? clamp01(Math.min(enter, exit)) : 0,
  };
}

/**
 * Inject crisp editorial CSS tokens, paper/film grain texture, and safe-zone layout utilities.
 */
export function injectEditorialTheme(themeName = "editorial-light", opts = {}) {
  const pal = EDITORIAL_THEMES[themeName] || EDITORIAL_THEMES["editorial-light"];
  const {
    width = 1080,
    height = 1920,
    scale = 1,
    displayFont = "'Instrument Serif', 'Georgia', 'Times New Roman', serif",
    sansFont = "'Plus Jakarta Sans', 'Inter', 'Helvetica Neue', system-ui, sans-serif",
    monoFont = "'JetBrains Mono', 'SF Mono', 'Consolas', monospace",
    showGrid = true,
  } = opts;

  let style = document.getElementById("kinearc-editorial-style");
  if (!style) {
    style = document.createElement("style");
    style.id = "kinearc-editorial-style";
    document.head.appendChild(style);
  }

  style.textContent = `
    :root {
      --ka-bg: ${pal.bg};
      --ka-bg-alt: ${pal.bgAlt};
      --ka-surface: ${pal.surface};
      --ka-ink: ${pal.ink};
      --ka-ink-soft: ${pal.inkSoft};
      --ka-ink-muted: ${pal.inkMuted};
      --ka-rule: ${pal.rule};
      --ka-accent: ${pal.accent};
      --ka-accent-2: ${pal.accent2};
      --ka-shadow: ${pal.shadow};
      --ka-font-display: ${displayFont};
      --ka-font-sans: ${sansFont};
      --ka-font-mono: ${monoFont};
    }
    * { box-sizing: border-box; }
    html, body {
      margin: 0; padding: 0; width: 100%; height: 100%; overflow: hidden;
      background: var(--ka-bg); color: var(--ka-ink);
      font-family: var(--ka-font-sans);
      -webkit-font-smoothing: antialiased;
      text-rendering: geometricPrecision;
    }
    .ka-stage {
      position: fixed; left: 0; top: 0;
      width: ${width}px; height: ${height}px;
      transform-origin: 0 0;
      transform: scale(${scale});
      background: radial-gradient(circle at 50% 34%, var(--ka-bg) 0%, var(--ka-bg-alt) 100%);
      overflow: hidden;
    }
    .ka-grid {
      position: absolute; inset: 0; pointer-events: none;
      display: ${showGrid ? "block" : "none"};
      background-image:
        linear-gradient(to right, var(--ka-rule) 1px, transparent 1px),
        linear-gradient(to bottom, var(--ka-rule) 1px, transparent 1px);
      background-size: 48px 48px;
      opacity: 0.55;
    }
    .ka-grain {
      position: absolute; inset: 0; pointer-events: none; opacity: 0.035;
      background-image: radial-gradient(var(--ka-ink) 0.75px, transparent 0.75px);
      background-size: 6px 6px;
    }
    .ka-card {
      background: var(--ka-surface);
      border: 1.5px solid var(--ka-rule);
      border-radius: 22px;
      box-shadow: var(--ka-shadow);
    }
    .ka-caption-bar {
      position: absolute;
      left: 72px; width: 858px;
      text-align: center;
      display: flex; flex-wrap: wrap; justify-content: center; gap: 10px 22px;
      pointer-events: none;
    }
    .ka-caption-word {
      display: inline-block;
      font-family: var(--ka-font-sans);
      font-weight: 700;
      line-height: 1.15;
      letter-spacing: -0.02em;
      transition: none;
    }
    .ka-caption-word.active {
      font-weight: 900;
      text-decoration: underline;
      text-decoration-thickness: 4px;
      text-underline-offset: 8px;
    }
  `;
  return pal;
}

/**
 * Mount a REAL illustrated PNG/SVG character puppet (NOT geometric circles!)
 * driven deterministically at 60fps from `voice_envelope.json`:
 *   - `idleSrc`: main transparent PNG/SVG illustration (mouth closed / resting)
 *   - `talkSrc`: optional mouth-open illustration frame (swapped on open vowels / rms > 0.14)
 *   - `blinkSrc`: optional eyes-closed illustration frame (swapped periodically every ~3.8s)
 *   - `poseMap`: optional `{ [poseName]: { idleSrc, talkSrc, blinkSrc } }` for scene mood swaps
 */
export function mountPuppetLayer(container, opts = {}) {
  const {
    idleSrc,
    talkSrc = null,
    blinkSrc = null,
    poseMap = null,
    x = 110,
    y = 1020,
    width = 220,
    height = 260,
    dropShadow = "drop-shadow(0 14px 22px rgba(15,23,42,0.18))",
  } = opts;

  const wrap = document.createElement("div");
  wrap.className = "ka-puppet";
  Object.assign(wrap.style, {
    position: "absolute",
    left: `${x}px`,
    top: `${y}px`,
    width: `${width}px`,
    height: `${height}px`,
    transformOrigin: "50% 85%",
    filter: dropShadow,
    willChange: "transform",
  });

  const img = document.createElement("img");
  img.alt = "";
  Object.assign(img.style, {
    width: "100%",
    height: "100%",
    objectFit: "contain",
    display: "block",
  });
  if (idleSrc) img.src = idleSrc;
  wrap.appendChild(img);
  container.appendChild(wrap);

  let lastSrc = img.src;

  function update(t, envelope, { pose = null, enter = 1, opacity = 1 } = {}) {
    const env = sampleVoiceEnvelope(envelope, t);
    const rms = clamp01(env.rms * 1.6);
    const activeSet = (pose && poseMap && poseMap[pose]) || { idleSrc, talkSrc, blinkSrc };

    const blinkPhase = (t + 0.7) % 3.85;
    const isBlinking = blinkPhase > 3.7 && blinkPhase < 3.83;
    const isTalking = rms > 0.13 && env.viseme !== "rest" && env.viseme !== "mbp";

    let wantSrc = activeSet.idleSrc || idleSrc || "";
    if (isBlinking && activeSet.blinkSrc) wantSrc = activeSet.blinkSrc;
    else if (isTalking && activeSet.talkSrc) wantSrc = activeSet.talkSrc;

    if (wantSrc && wantSrc !== lastSrc) {
      img.src = wantSrc;
      lastSrc = wantSrc;
    }

    const breathY = Math.sin(t * 2.3) * 3.0;
    const talkLift = rms * -6.0 * Math.abs(Math.sin(t * 11.5));
    const tiltDeg = Math.sin(t * 1.6) * 1.4 + rms * Math.sin(t * 8.0) * 1.8;
    const squash = 1 + rms * 0.025;
    const enterY = (1 - easeOutCubic(clamp01(enter))) * 24;

    wrap.style.opacity = String(clamp01(opacity));
    wrap.style.transform = `translate3d(0, ${(breathY + talkLift + enterY).toFixed(2)}px, 0) rotate(${tiltDeg.toFixed(2)}deg) scale(${(1 / squash).toFixed(4)}, ${squash.toFixed(4)})`;
  }

  return { el: wrap, img, update };
}

/**
 * Mount a crisp HTML/CSS anti-pill kinetic caption bar (Chromium subpixel rendering).
 */
export function mountCaptionBar(container, opts = {}) {
  const {
    y = 1410,
    fontSize = 54,
    dark = false,
    activeColor = dark ? "#FDE047" : "#D94E1F",
    emphasisColor = dark ? "#FB7185" : "#BE123C",
    baseColor = dark ? "#FFFFFF" : "#141821",
    dimColor = dark ? "rgba(255,255,255,0.68)" : "rgba(20,24,33,0.58)",
  } = opts;

  const bar = document.createElement("div");
  bar.className = "ka-caption-bar";
  bar.style.top = `${y}px`;
  bar.style.fontSize = `${fontSize}px`;
  container.appendChild(bar);

  let lastChunkKey = "";

  function update(chunks, t, overrides = {}) {
    const aCol = overrides.activeColor ?? activeColor;
    const eCol = overrides.emphasisColor ?? emphasisColor;
    const bCol = overrides.baseColor ?? baseColor;
    const dCol = overrides.dimColor ?? dimColor;
    const shadow = overrides.dark ?? dark
      ? "0 4px 18px rgba(0,0,0,0.85), 0 1px 3px rgba(0,0,0,0.9)"
      : "0 2px 12px rgba(246,242,234,0.95)";

    let chunk = null;
    if (Array.isArray(chunks)) {
      for (let i = 0; i < chunks.length; i++) {
        const c = chunks[i];
        const nextS = i + 1 < chunks.length ? chunks[i + 1].start : c.end + 0.35;
        if (t >= c.start - 0.04 && t < Math.min(c.end + 0.28, nextS - 0.02)) {
          chunk = c;
          break;
        }
      }
    }

    if (!chunk || !Array.isArray(chunk.words) || chunk.words.length === 0) {
      bar.style.opacity = "0";
      return;
    }

    const enter = springProgress(t - chunk.start, { duration: 0.22, damping: 16, stiffness: 280 });
    const alpha = clamp01((t - chunk.start + 0.04) / 0.11);
    bar.style.opacity = String(alpha);
    bar.style.transform = `translate3d(0, ${((1 - enter) * 14).toFixed(2)}px, 0)`;

    const key = `${chunk.start}:${chunk.text}`;
    if (key !== lastChunkKey) {
      bar.innerHTML = "";
      for (const w of chunk.words) {
        const sp = document.createElement("span");
        sp.className = "ka-caption-word";
        sp.textContent = String(w.word);
        bar.appendChild(sp);
      }
      lastChunkKey = key;
    }

    const spans = bar.children;
    for (let i = 0; i < chunk.words.length && i < spans.length; i++) {
      const w = chunk.words[i];
      const sp = spans[i];
      const isActive = t >= w.start - 0.02 && t <= w.end + 0.08;
      const isPast = t > w.end + 0.08;
      const isEmph = Boolean(w.emphasis);
      sp.classList.toggle("active", isActive || isEmph);
      sp.style.textShadow = shadow;
      if (isEmph) {
        sp.style.color = eCol;
        sp.style.transform = isActive ? "scale(1.06)" : "scale(1)";
      } else if (isActive) {
        sp.style.color = aCol;
        sp.style.transform = "scale(1.05)";
      } else {
        sp.style.color = isPast ? bCol : dCol;
        sp.style.transform = "scale(1)";
      }
    }
  }

  return { el: bar, update };
}

/**
 * Mount a razor-sharp deterministic SVG line chart (Data Story archetype).
 */
export function mountChartSVG(container, opts = {}) {
  const {
    width = 780,
    height = 380,
    points = [12, 24, 21, 38, 52, 74, 88],
    labels = [],
    accent = "#D94E1F",
    strokeColor = "#141821",
    gridColor = "rgba(20,24,33,0.12)",
  } = opts;

  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  svg.setAttribute("width", String(width));
  svg.setAttribute("height", String(height));

  const padL = 44, padR = 28, padT = 32, padB = 46;
  const plotW = width - padL - padR;
  const plotH = height - padT - padB;
  const minV = Math.min(...points);
  const maxV = Math.max(...points, minV + 1);

  for (let i = 0; i <= 4; i++) {
    const gy = padT + (plotH * i) / 4;
    const line = document.createElementNS(ns, "line");
    line.setAttribute("x1", String(padL));
    line.setAttribute("x2", String(width - padR));
    line.setAttribute("y1", String(gy));
    line.setAttribute("y2", String(gy));
    line.setAttribute("stroke", gridColor);
    line.setAttribute("stroke-width", "1.5");
    svg.appendChild(line);
  }

  const coords = points.map((v, i) => ({
    x: padL + (i / Math.max(1, points.length - 1)) * plotW,
    y: padT + plotH - ((v - minV) / (maxV - minV)) * plotH,
    v,
  }));

  const d = coords.map((c, i) => `${i === 0 ? "M" : "L"}${c.x.toFixed(1)},${c.y.toFixed(1)}`).join(" ");
  const path = document.createElementNS(ns, "path");
  path.setAttribute("d", d);
  path.setAttribute("fill", "none");
  path.setAttribute("stroke", accent);
  path.setAttribute("stroke-width", "5");
  path.setAttribute("stroke-linecap", "round");
  path.setAttribute("stroke-linejoin", "round");
  svg.appendChild(path);

  const dot = document.createElementNS(ns, "circle");
  dot.setAttribute("r", "8");
  dot.setAttribute("fill", accent);
  dot.setAttribute("stroke", strokeColor);
  dot.setAttribute("stroke-width", "2.5");
  svg.appendChild(dot);

  if (labels.length) {
    labels.forEach((lbl, i) => {
      if (i >= coords.length) return;
      const txt = document.createElementNS(ns, "text");
      txt.setAttribute("x", String(coords[i].x));
      txt.setAttribute("y", String(height - 14));
      txt.setAttribute("text-anchor", "middle");
      txt.setAttribute("font-size", "16");
      txt.setAttribute("font-family", "var(--ka-font-mono)");
      txt.setAttribute("fill", "var(--ka-ink-muted)");
      txt.textContent = String(lbl);
      svg.appendChild(txt);
    });
  }

  container.appendChild(svg);

  function update(progress) {
    const p = easeInOutCubic(clamp01(progress));
    const totalLen = typeof path.getTotalLength === "function" ? path.getTotalLength() : 1000;
    path.style.strokeDasharray = `${totalLen}`;
    path.style.strokeDashoffset = `${totalLen * (1 - p)}`;
    if (typeof path.getPointAtLength === "function") {
      const pt = path.getPointAtLength(totalLen * p);
      dot.setAttribute("cx", String(pt.x));
      dot.setAttribute("cy", String(pt.y));
    }
  }

  return { svg, update };
}

/**
 * Mount a clean editorial SVG leader-line callout (Hardware Breakdown / Product Teardown archetype).
 */
export function mountCalloutSVG(container, opts = {}) {
  const {
    width = 1080,
    height = 1920,
    from = [540, 760],
    elbow = [640, 620],
    to = [820, 620],
    title = "CORE MODULE",
    subtitle = "SPECIFICATION",
    accent = "#D94E1F",
    ink = "#141821",
  } = opts;

  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  Object.assign(svg.style, { position: "absolute", inset: "0", pointerEvents: "none" });

  const poly = document.createElementNS(ns, "path");
  poly.setAttribute("d", `M${from[0]},${from[1]} L${elbow[0]},${elbow[1]} L${to[0]},${to[1]}`);
  poly.setAttribute("fill", "none");
  poly.setAttribute("stroke", ink);
  poly.setAttribute("stroke-width", "2.5");
  svg.appendChild(poly);

  const pin = document.createElementNS(ns, "circle");
  pin.setAttribute("cx", String(from[0]));
  pin.setAttribute("cy", String(from[1]));
  pin.setAttribute("r", "6");
  pin.setAttribute("fill", accent);
  svg.appendChild(pin);

  const alignRight = to[0] < elbow[0];
  const tx = to[0] + (alignRight ? -12 : 12);
  const gText = document.createElementNS(ns, "g");

  const t1 = document.createElementNS(ns, "text");
  t1.setAttribute("x", String(tx));
  t1.setAttribute("y", String(to[1] - 4));
  t1.setAttribute("text-anchor", alignRight ? "end" : "start");
  t1.setAttribute("font-size", "24");
  t1.setAttribute("font-weight", "800");
  t1.setAttribute("font-family", "var(--ka-font-sans)");
  t1.setAttribute("fill", ink);
  t1.textContent = title;
  gText.appendChild(t1);

  if (subtitle) {
    const t2 = document.createElementNS(ns, "text");
    t2.setAttribute("x", String(tx));
    t2.setAttribute("y", String(to[1] + 22));
    t2.setAttribute("text-anchor", alignRight ? "end" : "start");
    t2.setAttribute("font-size", "17");
    t2.setAttribute("font-weight", "700");
    t2.setAttribute("font-family", "var(--ka-font-mono)");
    t2.setAttribute("fill", accent);
    t2.textContent = subtitle;
    gText.appendChild(t2);
  }
  svg.appendChild(gText);
  container.appendChild(svg);

  function update(progress) {
    const p = easeOutCubic(clamp01(progress));
    const len = typeof poly.getTotalLength === "function" ? poly.getTotalLength() : 400;
    poly.style.strokeDasharray = `${len}`;
    poly.style.strokeDashoffset = `${len * (1 - p)}`;
    pin.style.opacity = String(clamp01(p * 3));
    gText.style.opacity = String(clamp01((p - 0.45) / 0.55));
  }

  return { svg, update };
}
