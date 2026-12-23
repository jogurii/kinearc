#!/usr/bin/env python3
"""
retention_audit.py — Pre-Render Retention Critic & Anti-AI-Slop QA Gate for kinearc.

Inspects a compiled `timeline.json` (plus optional `storyboard.json` and `voice.wav`)
BEFORE committing GPU/Chromium render time and flags:
  1. Hook duration (> 2.4s = high swipe-away risk)
  2. Visual stagnancy / dead screens (> 2.8s without beat cut, overlay, or keyword event)
  3. On-screen caption density (> 6 words or > 26 chars in a single chunk)
  4. Dead-air audio gaps between spoken words (> 0.65s)
  5. Anti-AI-slop clutter & pill check (flags `karaoke-pill` caption style or > 3 stacked overlays per beat)
  6. Safe-zone coordinate violations (overlays placed outside x:[72..930], y:[220..1560])

Outputs a structured 0-100 score + severity-tagged fix list.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SAFE_X0, SAFE_X1 = 72, 930
SAFE_Y0, SAFE_Y1 = 220, 1560

# The pacing table in references/director-shot-sheet.md mirrors these limits; a test keeps them equal.
AUDIT_PROFILES: dict[str, dict[str, float]] = {
    "fast-shorts": {
        "max_hook_sec": 2.6,
        "max_stagnant_sec": 3.0,
        "max_silence_sec": 0.70,
        "min_avg_scene_sec": 1.2,
        "max_shot_sec": 3.0,
    },
    "human-explainer": {
        "max_hook_sec": 6.8,
        "max_stagnant_sec": 11.0,
        "max_silence_sec": 1.15,
        "min_avg_scene_sec": 4.0,
        "max_shot_sec": 6.0,
    },
    "cinematic": {
        "max_hook_sec": 8.5,
        "max_stagnant_sec": 14.0,
        "max_silence_sec": 1.60,
        "min_avg_scene_sec": 4.5,
        "max_shot_sec": 10.0,
    },
}


def _beat_span(b: dict[str, Any]) -> float:
    return float(b.get("duration") or (float(b.get("end", 0)) - float(b.get("start", 0))))


def _scene_spans(beats: list[dict[str, Any]]) -> list[float]:
    """Sum consecutive beats that share a `scene_id`; a beat without one is its own scene."""
    spans: list[float] = []
    prev = ""
    for b in beats:
        sid = str(b.get("scene_id") or "").strip()
        if sid and sid == prev:
            spans[-1] += _beat_span(b)
        else:
            spans.append(_beat_span(b))
        prev = sid
    return spans


def audit_timeline(
    timeline_path: str | Path,
    *,
    profile: str = "fast-shorts",
    max_hook_sec: float | None = None,
    max_stagnant_sec: float | None = None,
    max_silence_sec: float | None = None,
    max_caption_words: int = 5,
    strict: bool = False,
) -> dict[str, Any]:
    prof = AUDIT_PROFILES.get(profile, AUDIT_PROFILES["fast-shorts"])
    hook_lim = float(prof["max_hook_sec"] if max_hook_sec is None else max_hook_sec)
    stag_lim = float(prof["max_stagnant_sec"] if max_stagnant_sec is None else max_stagnant_sec)
    sil_lim = float(prof["max_silence_sec"] if max_silence_sec is None else max_silence_sec)
    min_avg_scene = float(prof["min_avg_scene_sec"])

    tl_p = Path(timeline_path).resolve()
    if not tl_p.is_file():
        raise FileNotFoundError(f"timeline.json not found: {tl_p}")
    tl = json.loads(tl_p.read_text(encoding="utf-8-sig"))

    issues: list[dict[str, Any]] = []
    score = 100

    def _add(severity: str, code: str, message: str, penalty: int, *, t: float | None = None, beat: str | None = None) -> None:
        nonlocal score
        score = max(0, score - penalty)
        entry: dict[str, Any] = {"severity": severity, "code": code, "message": message}
        if t is not None:
            entry["t"] = round(float(t), 3)
        if beat:
            entry["beat"] = beat
        issues.append(entry)

    beats = tl.get("beats") or []
    words = tl.get("words") or []
    captions = tl.get("captions") or []
    kw = tl.get("keyword_events") or {}
    duration = float(tl.get("duration") or 0.0)

    # 1. Hook & rushed-pacing check
    if not beats:
        _add("error", "NO_BEATS", "Timeline has zero beats.", 40)
    else:
        first_beat = beats[0]
        hook_dur = _beat_span(first_beat)
        if hook_dur > hook_lim:
            _add(
                "warn",
                "SLOW_HOOK",
                f"Opening hook beat '{first_beat.get('id')}' is {hook_dur:.2f}s (target <= {hook_lim:.1f}s for '{profile}' profile).",
                12,
                t=0.0,
                beat=str(first_beat.get("id")),
            )
        if profile in ("human-explainer", "cinematic") and len(beats) >= 2:
            scene_spans = _scene_spans(beats)
            avg_scene = sum(scene_spans) / len(scene_spans)
            if avg_scene < min_avg_scene:
                _add(
                    "warn",
                    "RUSHED_PACING",
                    f"Average scene duration is {avg_scene:.2f}s (< {min_avg_scene:.1f}s for '{profile}'). "
                    "If several beats are shots of one scene, give them the same `scene_id`.",
                    14,
                    t=0.0,
                )

    # 2. Visual event cadence / stagnancy check (storyboards with camera data use the tighter shot limit)
    if max_stagnant_sec is None and any(b.get("camera_preset") or b.get("framing") for b in beats):
        stag_lim = min(stag_lim, float(prof["max_shot_sec"]))
    visual_events = sorted(
        {
            0.0,
            *[float(b.get("start", 0.0)) for b in beats],
            *[float(v) for v in kw.values() if isinstance(v, (int, float))],
            duration,
        }
    )
    for i in range(len(visual_events) - 1):
        gap = visual_events[i + 1] - visual_events[i]
        if gap > stag_lim:
            _add(
                "warn",
                "VISUAL_STAGNANCY",
                f"Visual cadence gap of {gap:.2f}s between {visual_events[i]:.2f}s and {visual_events[i+1]:.2f}s (> {stag_lim:.1f}s).",
                8,
                t=visual_events[i],
            )

    # 3. Caption density & anti-pill check
    cap_style = str(tl.get("caption_style") or "").strip().lower()
    if cap_style == "karaoke-pill":
        _add(
            "warn",
            "PILL_SLOP",
            "Caption style is set to 'karaoke-pill'. Prefer 'editorial-clean', 'wordography-bold', or 'minimal-cinema' for hand-crafted look.",
            10,
        )
    for idx, ch in enumerate(captions):
        cwords = ch.get("words") or []
        text = str(ch.get("text") or "")
        if len(cwords) > max_caption_words or len(text) > 28:
            _add(
                "warn",
                "DENSE_CAPTION",
                f"Caption chunk #{idx+1} ('{text}') has {len(cwords)} words / {len(text)} chars (target <= {max_caption_words} words, <= 28 chars).",
                4,
                t=float(ch.get("start", 0.0)),
            )

    # 4. Dead-air silence check between spoken words
    for i in range(len(words) - 1):
        w_gap = float(words[i + 1].get("start", 0.0)) - float(words[i].get("end", 0.0))
        if w_gap > sil_lim:
            _add(
                "warn",
                "DEAD_AIR",
                f"Audio gap of {w_gap:.2f}s between '{words[i].get('word')}' and '{words[i+1].get('word')}' (> {sil_lim:.2f}s).",
                6,
                t=float(words[i].get("end", 0.0)),
            )

    # 5. Clutter & safe-zone check per beat (the safe zone is defined for 9:16 only)
    vertical = float(tl.get("height") or 1920) > float(tl.get("width") or 1080)
    for b in beats:
        bid = str(b.get("id") or "beat")
        ovs = b.get("overlays") or []
        if len(ovs) > 3:
            _add(
                "warn",
                "OVERLAY_CLUTTER",
                f"Beat '{bid}' stacks {len(ovs)} overlays simultaneously (> 3 looks cluttered; keep 0-2 focal elements per beat).",
                10,
                t=float(b.get("start", 0.0)),
                beat=bid,
            )
        for ov in ovs if vertical else ():
            for xk in ("x", "label_x"):
                if xk in ov and ov[xk] is not None:
                    xv = float(ov[xk])
                    if xv < SAFE_X0 or xv > SAFE_X1:
                        _add(
                            "warn",
                            "SAFE_ZONE_X",
                            f"Beat '{bid}' overlay '{ov.get('type')}' {xk}={xv:.0f} sits outside 9:16 safe X [{SAFE_X0}..{SAFE_X1}].",
                            6,
                            t=float(b.get("start", 0.0)),
                            beat=bid,
                        )
            for yk in ("y", "label_y"):
                if yk in ov and ov[yk] is not None:
                    yv = float(ov[yk])
                    if yv < SAFE_Y0 or yv > SAFE_Y1:
                        _add(
                            "warn",
                            "SAFE_ZONE_Y",
                            f"Beat '{bid}' overlay '{ov.get('type')}' {yk}={yv:.0f} sits outside 9:16 safe Y [{SAFE_Y0}..{SAFE_Y1}].",
                            6,
                            t=float(b.get("start", 0.0)),
                            beat=bid,
                        )

    # 6. Shot variety & anti-repetition check (30-degree / scale-jump rule)
    shot_sigs: list[tuple[str, str, str, float]] = []
    for b in beats:
        room = str(b.get("room") or b.get("set") or "").strip().lower()
        cam = str(b.get("camera_preset") or b.get("framing") or "").strip().lower()
        if room or cam:
            shot_sigs.append((room, cam, str(b.get("id") or "beat"), float(b.get("start", 0.0))))
    for i in range(len(shot_sigs) - 1):
        r1, c1, _, _ = shot_sigs[i]
        r2, c2, bid2, t2 = shot_sigs[i + 1]
        if r1 and c1 and r1 == r2 and c1 == c2:
            _add(
                "warn",
                "REPETITIVE_SHOT_FRAMING",
                f"Beat '{bid2}' repeats identical room+framing ('{r2}' / '{c2}') back-to-back. Vary shot scale, angle (>=30 deg), or cutaway.",
                8,
                t=t2,
                beat=bid2,
            )
    if duration >= 35.0 and len(shot_sigs) >= 4:
        unique_combos = {(r, c) for r, c, _, _ in shot_sigs}
        min_combos = max(4, int(duration // 8.0))
        if len(unique_combos) < min_combos:
            _add(
                "warn",
                "LOW_SHOT_VARIETY",
                f"Only {len(unique_combos)} unique (room, framing) combinations across {duration:.1f}s (target >= {min_combos} to avoid visual repetition).",
                10,
                t=0.0,
            )

    # 7. Anti-AI-slop: consecutive repeated layout check
    prev_layout = None
    for b in beats:
        lay = b.get("layout") or b.get("template")
        if lay and prev_layout and str(lay) == str(prev_layout):
            _add(
                "warn",
                "REPEATED_LAYOUT",
                f"Beat '{b.get('id')}' repeats the same layout '{lay}' as the previous beat. Vary composition/scale.",
                8,
                t=float(b.get("start", 0.0)),
                beat=str(b.get("id") or ""),
            )
        prev_layout = lay

    # 8. Anti-AI-slop audio checks (monotone SFX or custom synth scripts)
    cues_path = tl_p.parent / "audio" / "cues.json"
    if not cues_path.is_file():
        cues_path = tl_p.parent / "cues.json"
    if cues_path.is_file():
        try:
            cues = json.loads(cues_path.read_text(encoding="utf-8-sig"))
            if isinstance(cues, list) and len(cues) >= 4:
                files = [str(c.get("file", "")) for c in cues if isinstance(c, dict)]
                counts: dict[str, int] = {}
                for f in files:
                    counts[f] = counts.get(f, 0) + 1
                top_two = sum(sorted(counts.values(), reverse=True)[:2])
                if files and (top_two / len(files)) > 0.65 and len(counts) <= 3:
                    _add(
                        "warn",
                        "MONOTONE_SFX",
                        f"cues.json repeats only {len(counts)} unique SFX across {len(files)} cues. Use varied physical foley from Sonniss/Stable Audio.",
                        8,
                    )
                if any("sfx_custom" in f.replace("\\", "/") for f in files):
                    _add(
                        "warn",
                        "SYNTH_AUDIO_SUSPECT",
                        "cues.json points to 'sfx_custom/' — ensure these are real Sonniss/Stable Audio assets, not procedural NumPy synth.",
                        10,
                    )
        except Exception:
            pass

    grade = "A" if score >= 90 else ("B" if score >= 78 else ("C" if score >= 62 else "D"))
    passed = score >= 75 and (not strict or len(issues) == 0)
    return {
        "ok": True,
        "profile": profile,
        "passed": passed,
        "score": score,
        "grade": grade,
        "duration": round(duration, 3),
        "beat_count": len(beats),
        "caption_chunks": len(captions),
        "issue_count": len(issues),
        "issues": issues,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="retention_audit.py", description="Pre-render mode-aware pacing & anti-AI-slop audit gate for kinearc timelines.")
    parser.add_argument("--timeline", default=None, help="Path to compiled timeline.json")
    parser.add_argument("--profile", choices=tuple(AUDIT_PROFILES.keys()), default="fast-shorts", help="Pacing profile: fast-shorts, human-explainer, or cinematic")
    parser.add_argument("--max-hook", type=float, default=None)
    parser.add_argument("--max-stagnant", type=float, default=None)
    parser.add_argument("--max-silence", type=float, default=None)
    parser.add_argument("--strict", action="store_true", help="Exit nonzero if any warning or error is present")
    parser.add_argument("--self-test", action="store_true", help="Run built-in anti-AI-slop audit checks")
    return parser


def self_test() -> None:
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        tl = {
            "duration": 10.0,
            "beats": [
                {"id": "b1", "start": 0.0, "end": 4.0, "layout": "split-card"},
                {"id": "b2", "start": 4.0, "end": 10.0, "layout": "split-card"},
            ],
            "words": [],
            "captions": [],
        }
        (p / "timeline.json").write_text(json.dumps(tl), encoding="utf-8")
        (p / "audio").mkdir()
        cues = [{"file": "audio/sfx_custom/beep.wav", "time": float(i), "volume": 0.2} for i in range(5)]
        (p / "audio" / "cues.json").write_text(json.dumps(cues), encoding="utf-8")
        res = audit_timeline(p / "timeline.json", profile="human-explainer")
        codes = {i["code"] for i in res["issues"]}
        assert "REPEATED_LAYOUT" in codes, codes
        assert "MONOTONE_SFX" in codes, codes
        assert "SYNTH_AUDIO_SUSPECT" in codes, codes
    print(json.dumps({"ok": True, "self_test": "retention_audit passed"}))


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.self_test:
        self_test()
        return 0
    if not args.timeline:
        print(json.dumps({"ok": False, "error": "--timeline is required"}))
        return 2
    res = audit_timeline(
        args.timeline,
        profile=args.profile,
        max_hook_sec=args.max_hook,
        max_stagnant_sec=args.max_stagnant,
        max_silence_sec=args.max_silence,
        strict=args.strict,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if (res["passed"] or not args.strict) else 2


if __name__ == "__main__":
    sys.exit(main())
