#!/usr/bin/env python3
"""
publish_pack.py — Auto Multi-Platform Publish Metadata Pack Generator for kinearc.

Turns a compiled `timeline.json` (and optional `storyboard.json`) into ready-to-paste
TikTok, Instagram Reels, and YouTube Shorts titles, hook captions, SEO descriptions,
niche hashtags, and engagement pinned-comment bait (`publish_pack.json` + `publish_pack.md`).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


def _extract_keywords(text: str, lang: str = "id") -> list[str]:
    stop = {
        "yang", "dan", "di", "ke", "dari", "ini", "itu", "untuk", "pada", "dengan", "tidak", "bisa", "akan",
        "kenapa", "pernah", "kalau", "gimana", "bagaimana", "apakah", "hanya", "saat", "atau", "karena",
        "the", "and", "for", "that", "this", "with", "from", "your", "have", "what", "when", "into", "never",
    }
    words = re.findall(r"[A-Za-zÀ-ÿ0-9]{4,}", text.lower())
    seen: list[str] = []
    for w in words:
        if w in stop or w.isdigit():
            continue
        if w not in seen:
            seen.append(w)
        if len(seen) >= 6:
            break
    return seen


def generate_publish_pack(
    timeline_path: str | Path,
    *,
    out_dir: str | Path | None = None,
    niche: str = "explainer",
) -> dict[str, Any]:
    tl_p = Path(timeline_path).resolve()
    if not tl_p.is_file():
        raise FileNotFoundError(f"timeline.json not found: {tl_p}")
    tl = json.loads(tl_p.read_text(encoding="utf-8-sig"))

    lang = str(tl.get("language") or "id").lower()
    title = str(tl.get("title") or "Untitled Short").strip()
    beats = tl.get("beats") or []
    full_script = " ".join(str(b.get("text") or b.get("narration") or "").replace("*", "") for b in beats).strip()
    hook_line = str((beats[0].get("text") or beats[0].get("narration") or title) if beats else title).replace("*", "").strip()
    kws = _extract_keywords(f"{title} {full_script}", lang=lang)
    base_tags = [f"#{k}" for k in kws[:4]]

    if lang.startswith("id"):
        hook_titles = [
            title,
            f"Fakta di balik: {title}",
            f"Banyak yang salah kira soal {kws[0] if kws else 'ini'}...",
        ]
        pinned_comment = f"Menurut kamu bagian mana yang paling nggak nyangka? Tulis topik berikutnya yang mau dibedah 3D di bawah 👇"
        tiktok_tags = base_tags + ["#faktamenarik", "#edukasi", "#teknologi", "#fyp"]
        reels_tags = base_tags + ["#faktaunik", "#animasi3d", "#belajarsingkat", "#reelsindonesia"]
        shorts_tags = base_tags + ["#shorts", "#faktasains", "#edukasiindonesia"]
        yt_desc = f"{hook_line}\n\nPenjelasan singkat & visual 3D dalam {round(float(tl.get('duration') or 0), 1)} detik.\n\n{' '.join(shorts_tags)}"
        ig_caption = f"{hook_line}\n\nSimpan video ini biar nggak lupa — dan tulis topik selanjutnya di komentar.\n.\n{' '.join(reels_tags)}"
        tt_caption = f"{hook_line} {' '.join(tiktok_tags[:6])}"
    else:
        hook_titles = [
            title,
            f"The real reason behind {title.lower()}",
            f"Most people get {kws[0] if kws else 'this'} completely wrong",
        ]
        pinned_comment = "What surprised you most here? Drop the next mechanism you want broken down in 3D below 👇"
        tiktok_tags = base_tags + ["#didyouknow", "#engineering", "#3danimation", "#explained"]
        reels_tags = base_tags + ["#howitworks", "#motiondesign", "#sciencefacts", "#reels"]
        shorts_tags = base_tags + ["#shorts", "#explained", "#3d"]
        yt_desc = f"{hook_line}\n\nA {round(float(tl.get('duration') or 0), 1)}s visual breakdown.\n\n{' '.join(shorts_tags)}"
        ig_caption = f"{hook_line}\n\nSave this for later & comment what mechanism we should dissect next.\n.\n{' '.join(reels_tags)}"
        tt_caption = f"{hook_line} {' '.join(tiktok_tags[:6])}"

    pack = {
        "ok": True,
        "title": title,
        "language": lang,
        "niche": niche,
        "duration_sec": round(float(tl.get("duration") or 0.0), 2),
        "hook_titles": hook_titles,
        "pinned_comment_bait": pinned_comment,
        "platforms": {
            "tiktok": {"caption": tt_caption, "hashtags": tiktok_tags},
            "instagram_reels": {"caption": ig_caption, "hashtags": reels_tags},
            "youtube_shorts": {"title": hook_titles[0][:95], "description": yt_desc, "hashtags": shorts_tags},
        },
    }

    target_dir = Path(out_dir).resolve() if out_dir else tl_p.parent
    target_dir.mkdir(parents=True, exist_ok=True)
    json_path = target_dir / "publish_pack.json"
    md_path = target_dir / "publish_pack.md"
    json_path.write_text(json.dumps(pack, indent=2, ensure_ascii=False), encoding="utf-8")

    md = f"""# Publish Pack — {title} ({lang.upper()})

**Duration:** {pack['duration_sec']}s

## Hook Title Options
1. {hook_titles[0]}
2. {hook_titles[1]}
3. {hook_titles[2]}

## Pinned Comment Bait
> {pinned_comment}

## TikTok
```text
{tt_caption}
```

## Instagram Reels
```text
{ig_caption}
```

## YouTube Shorts
**Title:** `{pack['platforms']['youtube_shorts']['title']}`
```text
{yt_desc}
```
"""
    md_path.write_text(md, encoding="utf-8")
    pack["json_path"] = str(json_path)
    pack["md_path"] = str(md_path)
    return pack


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="publish_pack.py", description="Generate TikTok, Reels & YouTube Shorts publish metadata packs.")
    parser.add_argument("--timeline", required=True, help="Path to compiled timeline.json")
    parser.add_argument("--out-dir", help="Output folder for publish_pack.json & publish_pack.md (defaults to timeline dir)")
    parser.add_argument("--niche", default="explainer")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    res = generate_publish_pack(args.timeline, out_dir=args.out_dir, niche=args.niche)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
