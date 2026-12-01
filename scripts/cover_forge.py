#!/usr/bin/env python3
"""
cover_forge.py — Auto-Cover / Viral Grid Thumbnail Generator for kinearc Shorts/Reels/TikTok.

Selects the peak climax frame from a rendered MP4 (via `timeline.json` `keyword_events` or explicit `--time`),
applies crisp contrast + vignette framing, and stamps a bold 2-4 word title strictly inside the center
profile-grid safe window (`y: [480..1440]` in `1080x1920`) so 3:4 / 1:1 grid crops never clip the headline.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import cv2
import numpy as np


def _find_bold_font() -> str | None:
    candidates = [
        "C:/Windows/Fonts/seguibl.ttf",
        "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/impact.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    ]
    for p in candidates:
        if os.path.isfile(p):
            return p
    return None


def _pick_climax_time(timeline_path: Path | None, video_dur: float, event_name: str | None = None) -> float:
    if timeline_path and timeline_path.is_file():
        tl = json.loads(timeline_path.read_text(encoding="utf-8-sig"))
        kw = tl.get("keyword_events") or {}
        if event_name and event_name in kw:
            return max(0.0, float(kw[event_name]) + 0.08)
        for pref in ("brake_lock", "impact", "climax", "reveal", "twist"):
            if pref in kw:
                return max(0.0, float(kw[pref]) + 0.08)
        if kw:
            vals = sorted(float(v) for v in kw.values())
            return max(0.0, vals[len(vals) // 2] + 0.05)
    return round(video_dur * 0.55, 2)


def _probe_duration(video_path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(video_path),
        ],
        text=True,
    ).strip()
    return float(out) if out else 5.0


def _apply_cover_grade(bgr: np.ndarray) -> np.ndarray:
    """Apply subtle punchy contrast + top/bottom vignette scrim for cover readability."""
    img = bgr.astype(np.float32)
    h, w = img.shape[:2]
    # Mild S-curve / contrast & saturation boost
    img = np.clip((img - 128.0) * 1.08 + 128.0, 0.0, 255.0)
    hsv = cv2.cvtColor(img.astype(np.uint8), cv2.COLOR_BGR2HSV).astype(np.float32)
    hsv[:, :, 1] = np.clip(hsv[:, :, 1] * 1.12, 0.0, 255.0)
    graded = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32)

    # Radial vignette + center-band legibility scrim
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    ny = (yy / max(1, h - 1) - 0.5) * 2.0
    nx = (xx / max(1, w - 1) - 0.5) * 2.0
    vig = np.clip(1.0 - 0.34 * (nx * nx * 0.55 + ny * ny * 0.85), 0.58, 1.0)
    graded *= vig[:, :, None]

    # Subtle dark band behind headline region (y in [0.28..0.52]) so bold cover text always pops
    band = np.exp(-((yy / h - 0.38) ** 2) / (2 * 0.095 ** 2))
    graded *= (1.0 - 0.36 * band[:, :, None])
    return np.clip(graded, 0, 255).astype(np.uint8)


def _draw_cover_text(
    bgr: np.ndarray,
    title: str,
    *,
    badge: str = "",
    accent_hex: str = "#fbbf24",
) -> np.ndarray:
    h, w = bgr.shape[:2]
    s = accent_hex.strip().lstrip("#")
    acc_rgb = (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)) if len(s) == 6 else (251, 191, 36)

    # Split title into 2 punchy lines inside the center grid-safe window
    words = title.strip().upper().split()
    if len(words) <= 2:
        lines = [" ".join(words)]
    else:
        mid = (len(words) + 1) // 2
        lines = [" ".join(words[:mid]), " ".join(words[mid:])]

    try:
        from PIL import Image, ImageDraw, ImageFont

        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        pil_img = Image.fromarray(rgb)
        draw = ImageDraw.Draw(pil_img, "RGBA")
        font_path = _find_bold_font()
        title_size = max(44, int(w * 0.098))
        badge_size = max(24, int(w * 0.036))
        font_title = ImageFont.truetype(font_path, title_size) if font_path else ImageFont.load_default()
        font_badge = ImageFont.truetype(font_path, badge_size) if font_path else ImageFont.load_default()

        center_y = int(h * 0.36)
        if badge:
            btxt = badge.strip().upper()
            bbox = draw.textbbox((0, 0), btxt, font=font_badge)
            bw = (bbox[2] - bbox[0]) + 46
            bh = (bbox[3] - bbox[1]) + 24
            bx = (w - bw) // 2
            by = center_y - int(title_size * 1.15) - bh
            draw.rounded_rectangle([bx, by, bx + bw, by + bh], radius=14, fill=(10, 14, 24, 220), outline=(*acc_rgb, 255), width=3)
            draw.text((w // 2, by + bh // 2), btxt, font=font_badge, fill=(*acc_rgb, 255), anchor="mm")

        line_gap = int(title_size * 1.12)
        start_y = center_y - int((len(lines) - 1) * line_gap * 0.5)
        for idx, line in enumerate(lines):
            # Auto-shrink slightly if line is wider than 82% of canvas
            cur_size = title_size
            cur_font = font_title
            while cur_size > 32 and font_path:
                tb = draw.textbbox((0, 0), line, font=cur_font)
                if (tb[2] - tb[0]) <= int(w * 0.82):
                    break
                cur_size -= 6
                cur_font = ImageFont.truetype(font_path, cur_size)
            ly = start_y + idx * line_gap
            fill_col = (*acc_rgb, 255) if idx == len(lines) - 1 and len(lines) > 1 else (248, 250, 252, 255)
            # Soft shadow + crisp dark stroke + fill
            draw.text((w // 2, ly + 8), line, font=cur_font, fill=(0, 0, 0, 180), anchor="mm", stroke_width=14, stroke_fill=(0, 0, 0, 180))
            draw.text((w // 2, ly), line, font=cur_font, fill=fill_col, anchor="mm", stroke_width=10, stroke_fill=(8, 11, 18, 255))

        return cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
    except Exception:
        # Pure OpenCV fallback
        out = bgr.copy()
        y0 = int(h * 0.36)
        for idx, line in enumerate(lines):
            scale = max(1.2, w / 520.0)
            (tw, th), _ = cv2.getTextSize(line, cv2.FONT_HERSHEY_SIMPLEX, scale, 6)
            x = max(40, (w - tw) // 2)
            y = y0 + idx * int(th * 1.5)
            cv2.putText(out, line, (x, y), cv2.FONT_HERSHEY_SIMPLEX, scale, (10, 12, 20), 14, cv2.LINE_AA)
            color = (acc_rgb[2], acc_rgb[1], acc_rgb[0]) if idx == len(lines) - 1 and len(lines) > 1 else (250, 250, 255)
            cv2.putText(out, line, (x, y), cv2.FONT_HERSHEY_SIMPLEX, scale, color, 5, cv2.LINE_AA)
        return out


def generate_cover(
    video_path: str | Path,
    out_path: str | Path,
    *,
    title: str,
    badge: str = "",
    time_sec: float | None = None,
    timeline_json: str | Path | None = None,
    event_name: str | None = None,
    accent: str = "#fbbf24",
) -> dict[str, Any]:
    vp = Path(video_path).resolve()
    if not vp.is_file():
        raise FileNotFoundError(f"Video not found: {vp}")
    dur = _probe_duration(vp)
    tl_p = Path(timeline_json).resolve() if timeline_json else None
    t_pick = float(time_sec) if time_sec is not None else _pick_climax_time(tl_p, dur, event_name=event_name)
    t_pick = max(0.0, min(max(0.0, dur - 0.05), t_pick))

    with tempfile.TemporaryDirectory(prefix="kinearc_cover_") as td:
        raw_png = Path(td) / "frame.png"
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-ss", f"{t_pick:.3f}", "-i", str(vp), "-frames:v", "1", str(raw_png)],
            check=True,
        )
        bgr = cv2.imread(str(raw_png))
        if bgr is None:
            raise RuntimeError(f"Failed to extract cover frame at t={t_pick:.2f}s from {vp}")

    graded = _apply_cover_grade(bgr)
    final = _draw_cover_text(graded, title, badge=badge, accent_hex=accent)
    out_p = Path(out_path).resolve()
    out_p.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out_p), final)
    return {
        "ok": True,
        "out": str(out_p),
        "time_s": round(t_pick, 3),
        "width": int(final.shape[1]),
        "height": int(final.shape[0]),
        "title": title,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cover_forge.py", description="Auto-generate bold grid-safe TikTok/Shorts/Reels cover thumbnails from rendered MP4s.")
    parser.add_argument("--video", required=True, help="Input rendered MP4 path")
    parser.add_argument("--out", required=True, help="Output cover PNG path")
    parser.add_argument("--title", required=True, help="Short 2-4 word cover headline")
    parser.add_argument("--badge", default="", help="Optional top eyebrow tag")
    parser.add_argument("--time", type=float, default=None, help="Timestamp in seconds (auto-picks climax from --timeline if omitted)")
    parser.add_argument("--timeline", default=None, help="Optional timeline.json for auto-climax frame selection")
    parser.add_argument("--event", default=None, help="Optional keyword_events key to lock cover frame onto")
    parser.add_argument("--accent", default="#fbbf24", help="Accent hex color (default #fbbf24)")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    res = generate_cover(
        args.video,
        args.out,
        title=args.title,
        badge=args.badge,
        time_sec=args.time,
        timeline_json=args.timeline,
        event_name=args.event,
        accent=args.accent,
    )
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
