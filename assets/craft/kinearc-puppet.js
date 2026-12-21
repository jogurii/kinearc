/**
 * kinearc-puppet.js - Voice-Envelope Lip-Sync Talking Portrait & Multi-Frame Sprite Controller.
 *
 * Drives 4-state mouth animation (closed / half / open / wide), natural periodic eye blinks,
 * emotion-synced expression switching, and velocity-gated full-body sprite animation strictly
 * from deterministic timeline time `t` and 60fps `voice_envelope.json`.
 */

/**
 * Sample a 60fps voice envelope array (values in [0..1]) at timestamp `t` seconds.
 */
export function sampleVoiceEnvelope(envelope, t, fps = 60) {
  if (!Array.isArray(envelope) || envelope.length === 0 || t < 0) return 0;
  const idx = Math.floor(t * fps);
  if (idx < 0 || idx >= envelope.length) return 0;
  const v = Number(envelope[idx]);
  return Number.isFinite(v) ? Math.max(0, Math.min(1, v)) : 0;
}

/**
 * Map instantaneous vocal energy + deterministic syllable modulation into 4 mouth shapes:
 *   0 = closed, 1 = half_open, 2 = open, 3 = wide_emphasis
 */
export function getLipSyncMouthState(energy, t, { threshold = 0.06 } = {}) {
  if (energy < threshold) return 0;
  // Subtle deterministic syllable flutter (~11 Hz) so sustained vowels feel articulated, not frozen
  const mod = 0.85 + 0.30 * Math.abs(Math.sin(t * 34.5));
  const level = energy * mod;
  if (level > 0.56) return 3;
  if (level > 0.28) return 2;
  return 1;
}

/**
 * Deterministic natural eye-blink trigger (blinks ~0.14s every 3.4-4.8s, never robotic metronome).
 */
export function isEyeBlinking(t, seedOffset = 0) {
  const cycle = 3.8 + (Math.sin((Math.floor(t / 3.8) + seedOffset) * 12.9898) * 0.5 + 0.5) * 1.1;
  const phase = (t + seedOffset * 0.73) % cycle;
  return phase >= cycle - 0.14;
}

/**
 * Resolve active emotion expression at time `t` from an ordered list of beat markers:
 *   [{ start: 0.0, emotion: "neutral" }, { start: 8.4, emotion: "skeptical" }, ...]
 */
export function getActiveEmotion(emotionBeats, t, fallback = "neutral") {
  if (!Array.isArray(emotionBeats) || emotionBeats.length === 0) return fallback;
  let active = fallback;
  for (let i = 0; i < emotionBeats.length; i++) {
    const b = emotionBeats[i];
    if (t >= Number(b.start || 0)) {
      active = b.emotion || fallback;
    } else {
      break;
    }
  }
  return active;
}

/**
 * Resolve full talking-portrait frame descriptor at time `t`:
 *   { emotion, mouthState, mouthName, blink, speaking }
 * Keep portrait grounded (no twitchy vertical bobbing).
 */
export function evaluateTalkingPortrait(t, { envelope = [], fps = 60, emotionBeats = [], seed = 1 } = {}) {
  const MOUTH_NAMES = ["closed", "half", "open", "wide"];
  const energy = sampleVoiceEnvelope(envelope, t, fps);
  const mouthState = getLipSyncMouthState(energy, t);
  const blink = isEyeBlinking(t, seed);
  const emotion = getActiveEmotion(emotionBeats, t, "neutral");
  return {
    emotion,
    mouthState,
    mouthName: MOUTH_NAMES[mouthState],
    blink,
    speaking: mouthState > 0,
    energy,
  };
}

/**
 * Velocity-gated multi-frame full-body sprite selector.
 * Immediately switches to standing idle when velocity === 0 so characters never moonwalk in place.
 */
export function selectSpriteFrame(frames, t, { fps = 10, velocity = 0, idleFrame = null, loop = true } = {}) {
  if (!Array.isArray(frames) || frames.length === 0) return idleFrame;
  if (idleFrame !== null && Math.abs(velocity) < 1e-4) {
    return idleFrame;
  }
  const rawIdx = Math.floor(Math.max(0, t) * fps);
  const idx = loop ? rawIdx % frames.length : Math.min(frames.length - 1, rawIdx);
  return frames[idx];
}
