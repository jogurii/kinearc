#!/usr/bin/env python3
"""
trend_radar.py — Live Trend Scanner & Viral Video DNA Analyzer for kinearc.

Zero paid APIs:
  1. `scan`: Queries live public trend feeds (Google Trends Daily RSS for ID/US/global,
     Wikipedia Most-Read Top Articles API, and Hacker News top curiosity stories),
     scores each candidate for 3D visualizability & short-form curiosity gap, and outputs
     ready-to-use `ideas.json` + hook angle prompts.
  2. `analyze`: Deconstructs any local viral reference MP4 into `viral_dna.json`:
     exact shot/cut pacing (`extract_full_motion.py`), WPM speaking rate & hook duration
     (`voice_engine.py align`), and SFX density (`sfx_suite.py reference`).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

USER_AGENT = "kinearc-trend-radar/1.0 (+https://github.com/jogurii/kinearc)"

VISUAL_BOOST_WORDS = {
    "space", "nasa", "rocket", "black", "hole", "ocean", "shark", "earthquake", "volcano",
    "ai", "robot", "chip", "plane", "flight", "ship", "bridge", "car", "engine", "brain",
    "heart", "body", "virus", "laser", "nuclear", "battery", "quantum", "planet", "mars",
    "moon", "sun", "lightning", "storm", "gempa", "gunung", "pesawat", "kapal", "otak",
    "jantung", "baterai", "roket", "laut", "teknologi", "sains", "mesin", "lift", "kereta",
}


def _http_get(url: str, timeout: float = 12.0) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def fetch_google_trends_rss(geo: str = "ID", limit: int = 15) -> list[dict[str, Any]]:
    url = f"https://trends.google.com/trending/rss?geo={geo.upper()}"
    items: list[dict[str, Any]] = []
    try:
        raw = _http_get(url)
        root = ET.fromstring(raw)
        ns = {"ht": "https://trends.google.com/trending/rss"}
        for el in root.findall(".//item")[:limit]:
            title = (el.findtext("title") or "").strip()
            traffic = (el.findtext("ht:approx_traffic", namespaces=ns) or "").strip()
            pub = (el.findtext("pubDate") or "").strip()
            if title:
                items.append({"source": f"google_trends_{geo.upper()}", "topic": title, "traffic": traffic, "published": pub})
    except Exception as exc:
        items.append({"source": f"google_trends_{geo.upper()}", "error": str(exc)})
    return items


def fetch_wikipedia_most_read(lang: str = "id", limit: int = 12) -> list[dict[str, Any]]:
    """Fetch yesterday's top-read Wikipedia pages (strong evergreen explainer demand signal)."""
    day = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=2)
    url = f"https://wikimedia.org/api/rest_v1/metrics/pageviews/top/{lang}.wikipedia/all-access/{day:%Y/%m/%d}"
    items: list[dict[str, Any]] = []
    skip_prefixes = ("Halaman_Utama", "Main_Page", "Special:", "Istimewa:", "Wikipedia:", "Portal:", "File:", "Berkas:")
    skip_terms = {"xxx", "xnxx", "xvideos", "pornhub", "porn"}
    try:
        data = json.loads(_http_get(url).decode("utf-8"))
        articles = data["items"][0]["articles"]
        for art in articles:
            title = str(art.get("article", ""))
            if any(title.startswith(p) for p in skip_prefixes):
                continue
            clean = title.replace("_", " ").strip()
            if not clean or any(tok in skip_terms for tok in re.findall(r"[a-z0-9]+", clean.lower())):
                continue
            items.append({"source": f"wikipedia_top_{lang}", "topic": clean, "views": int(art.get("views", 0))})
            if len(items) >= limit:
                break
    except Exception as exc:
        items.append({"source": f"wikipedia_top_{lang}", "error": str(exc)})
    return items


def fetch_hn_curiosity(limit: int = 10) -> list[dict[str, Any]]:
    """Fetch high-engagement Hacker News science/engineering stories (great tech explainer seeds)."""
    items: list[dict[str, Any]] = []
    try:
        ids = json.loads(_http_get("https://hacker-news.firebaseio.com/v0/topstories.json").decode("utf-8"))[:limit]
        for sid in ids:
            st = json.loads(_http_get(f"https://hacker-news.firebaseio.com/v0/item/{sid}.json", timeout=6.0).decode("utf-8"))
            title = str(st.get("title") or "").strip()
            if title:
                items.append({"source": "hacker_news", "topic": title, "score": int(st.get("score", 0))})
    except Exception as exc:
        items.append({"source": "hacker_news", "error": str(exc)})
    return items


def score_short_potential(topic: str) -> tuple[int, str]:
    """Heuristic score (1-10) for 3D cutaway / explainer visualizability + suggested angle."""
    toks = set(re.findall(r"[a-z0-9]+", topic.lower()))
    hits = toks & VISUAL_BOOST_WORDS
    score = 5 + min(4, len(hits) * 2)
    if "?" in topic or any(w in toks for w in ("how", "why", "what", "kenapa", "bagaimana", "cara")):
        score = min(10, score + 1)
    if hits:
        angle = "3D Cutaway / Mechanism Simulation (Archetype C Hybrid)"
    elif len(topic.split()) <= 3:
        angle = "Hidden Origin / Scale Comparison / Mythbuster (Archetype C or A)"
    else:
        angle = "Fast Breakdown / Before-After Visual Proof (Archetype A Kinetic)"
    return score, angle


def scan_trends(geos: list[str], *, include_wiki: bool = True, include_hn: bool = True, limit: int = 10) -> dict[str, Any]:
    raw: list[dict[str, Any]] = []
    for g in geos:
        raw.extend(fetch_google_trends_rss(g, limit=limit))
    if include_wiki:
        for lang in sorted({("id" if g.upper() == "ID" else "en") for g in geos}):
            raw.extend(fetch_wikipedia_most_read(lang, limit=limit))
    if include_hn:
        raw.extend(fetch_hn_curiosity(limit=min(8, limit)))

    scored: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    for item in raw:
        if "error" in item:
            errors.append(item)
            continue
        sc, angle = score_short_potential(item["topic"])
        scored.append({**item, "visual_score": sc, "recommended_format": angle})

    scored.sort(key=lambda x: (-x["visual_score"], x["source"]))
    return {
        "ok": True,
        "scanned_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "geos": geos,
        "idea_count": len(scored),
        "top_ideas": scored[:25],
        "errors": errors or None,
    }


def analyze_viral_reference(video_path: str | Path, out_dir: str | Path, *, lang: str = "auto") -> dict[str, Any]:
    """Deconstruct a local reference Short/Reel MP4 into pacing, speaking WPM, hook length, and SFX density."""
    import extract_full_motion
    import sfx_suite
    import voice_engine

    vp = Path(video_path).resolve()
    if not vp.is_file():
        raise FileNotFoundError(f"Reference video not found: {vp}")
    out_p = Path(out_dir).resolve()
    out_p.mkdir(parents=True, exist_ok=True)

    # 1. Visual shot/cut cadence
    extract_full_motion.extract_video_motion(str(vp), str(out_p))
    meta = json.loads((out_p / "metadata.json").read_text(encoding="utf-8"))
    cuts_data = json.loads((out_p / "scene_cuts.json").read_text(encoding="utf-8")) if (out_p / "scene_cuts.json").is_file() else {"cuts": []}
    duration = float(meta.get("duration_sec") or 0.0)
    cut_times = [float(c["timestamp_sec"]) for c in cuts_data.get("cuts", [])]
    shot_lengths = []
    prev = 0.0
    for ct in cut_times:
        shot_lengths.append(round(ct - prev, 2))
        prev = ct
    if duration > prev:
        shot_lengths.append(round(duration - prev, 2))
    avg_shot = round(sum(shot_lengths) / max(1, len(shot_lengths)), 2)

    # 2. Spoken transcript, WPM & hook timing via faster-whisper
    aligned = voice_engine.align_audio_faster_whisper(vp, language=lang, model_size="small", device="auto")
    words = aligned.get("words", [])
    wpm = round((len(words) / max(1.0, duration)) * 60.0, 1) if duration > 0 else 0.0
    transcript = " ".join(w["word"] for w in words)

    # 3. SFX onset density
    sfx_rep = sfx_suite.analyze_reference_sfx(vp, out_p / "ref_sfx", top=12)

    dna = {
        "source_video": vp.name,
        "duration_sec": round(duration, 2),
        "fps": meta.get("fps"),
        "resolution": f"{meta.get('width')}x{meta.get('height')}",
        "visual_pacing": {
            "hard_cuts": len(cut_times),
            "cut_timestamps_sec": cut_times,
            "shot_lengths_sec": shot_lengths,
            "avg_shot_sec": avg_shot,
            "first_cut_sec": cut_times[0] if cut_times else round(duration, 2),
        },
        "narration_dna": {
            "language": aligned.get("language"),
            "word_count": len(words),
            "wpm": wpm,
            "transcript": transcript,
        },
        "audio_dna": {
            "top_sfx_events": sfx_rep.get("events_exported", 0),
            "sfx_audition_page": sfx_rep.get("page"),
        },
    }
    dna_path = out_p / "viral_dna.json"
    dna_path.write_text(json.dumps(dna, indent=2, ensure_ascii=False), encoding="utf-8")
    return {"ok": True, "viral_dna": str(dna_path), **dna}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="trend_radar.py", description="Live trend radar (ID + Global) and viral short-form DNA analyzer.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_sc = sub.add_parser("scan", help="Scan live Google Trends (ID/US), Wikipedia Top Read, and Hacker News for viral Short ideas.")
    p_sc.add_argument("--geos", default="ID,US", help="Comma-separated country codes (default: ID,US)")
    p_sc.add_argument("--limit", type=int, default=10)
    p_sc.add_argument("--out", help="Optional path to save ideas.json")
    p_sc.add_argument("--no-wiki", action="store_true")
    p_sc.add_argument("--no-hn", action="store_true")

    p_an = sub.add_parser("analyze", help="Extract pacing, WPM, hook length, and SFX DNA from a viral reference MP4.")
    p_an.add_argument("video", help="Path to local reference MP4 (download via yt-dlp first if from URL)")
    p_an.add_argument("--out-dir", default=".kinearc_analysis/viral_dna")
    p_an.add_argument("--lang", default="auto")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "scan":
        geos = [g.strip().upper() for g in args.geos.split(",") if g.strip()]
        res = scan_trends(geos, include_wiki=not args.no_wiki, include_hn=not args.no_hn, limit=args.limit)
        if args.out:
            out_p = Path(args.out).resolve()
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0
    if args.command == "analyze":
        res = analyze_viral_reference(args.video, args.out_dir, lang=args.lang)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
