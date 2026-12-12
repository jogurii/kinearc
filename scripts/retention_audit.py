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

AUDIT_PROFILES: dict[str, dict[str, float]] = {
    "fast-shorts": {
        "max_hook_sec": 2.6,
        "max_stagnant_sec": 3.0,
        "max_silence_sec": 0.70,
        "min_avg_beat_sec": 1.2,
    },
    "human-explainer": {
        "max_hook_sec": 6.8,
        "max_stagnant_sec": 11.0,
        "max_silence_sec": 1.15,
        "min_avg_beat_sec": 4.0,
    },
    "cinematic": {
        "max_hook_sec": 8.5,
        "max_stagnant_sec": 14.0,
        "max_silence_sec": 1.60,
        "min_avg_beat_sec": 4.5,
    },
}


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
    min_avg_beat = float(prof["min_avg_beat_sec"])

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
        hook_dur = float(first_beat.get("duration") or (float(first_beat.get("end", 0)) - float(first_beat.get("start", 0))))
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
            avg_beat = sum(float(b.get("duration") or (float(b.get("end", 0)) - float(b.get("start", 0)))) for b in beats) / len(beats)
            if avg_beat < min_avg_beat:
                _add(
                    "warn",
                    "RUSHED_PACING",
                    f"Average beat duration is {avg_beat:.2f}s (< {min_avg_beat:.1f}s for '{profile}' — feels rushed/frantic).",
                    14,
                    t=0.0,
                )

    # 2. Visual event cadence / stagnancy check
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

    # 5. Clutter & safe-zone check per beat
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
        for ov in ovs:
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
    parser.add_argument("--timeline", required=True, help="Path to compiled timeline.json")
    parser.add_argument("--profile", choices=tuple(AUDIT_PROFILES.keys()), default="fast-shorts", help="Pacing profile: fast-shorts, human-explainer, or cinematic")
    parser.add_argument("--max-hook", type=float, default=None)
    parser.add_argument("--max-stagnant", type=float, default=None)
    parser.add_argument("--max-silence", type=float, default=None)
    parser.add_argument("--strict", action="store_true", help="Exit nonzero if any warning or error is present")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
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
