#!/usr/bin/env python3
"""
align_captions.py - Script-to-Timestamp Caption Aligner & Balanced Chunker for kinearc.

Never render raw ASR/Whisper text directly on screen (which introduces typos, broken hyphens
like "kira -kira", or split numbers like "1 .000"). This tool maps the clean human-edited
script onto ASR word timestamps via SequenceMatcher + linear interpolation, then splits
the aligned words into balanced, sentence-respecting 2-line subtitle chunks.

Usage:
  python align_captions.py --script script.txt --asr words.json --out captions_clean.json
  python align_captions.py --self-test
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
from pathlib import Path
from typing import Any


def _norm_token(word: str) -> str:
    return re.sub(r"[^a-z0-9]", "", word.lower())


def clean_script_tokens(script_text: str) -> list[str]:
    """Tokenize clean script while preserving punctuation attached to words and collapsing stray spaces."""
    text = script_text.strip()
    # Fix accidental spaced hyphens/decimals if any slipped in
    text = re.sub(r"(\w)\s+-\s*(\w)", r"\1-\2", text)
    text = re.sub(r"(\d)\s+([.,])\s*(\d)", r"\1\2\3", text)
    return [tok for tok in re.split(r"\s+", text) if tok]


def align_script_words(
    script_text: str,
    asr_words: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Map clean script tokens onto ASR word timestamps using SequenceMatcher + linear interpolation."""
    script_tokens = clean_script_tokens(script_text)
    if not script_tokens:
        return []
    if not asr_words:
        # Fallback synthetic pacing at 0.35s per word
        return [
            {"word": tok, "start": round(i * 0.35, 3), "end": round((i + 1) * 0.35, 3)}
            for i, tok in enumerate(script_tokens)
        ]

    # Normalize ASR input keys (accepts 'word'/'text', 'start'/'t0', 'end'/'t1')
    norm_asr: list[dict[str, Any]] = []
    for item in asr_words:
        w = str(item.get("word") if item.get("word") is not None else item.get("text", "")).strip()
        if not w:
            continue
        s = float(item.get("start") if item.get("start") is not None else item.get("t0", 0.0))
        e = float(item.get("end") if item.get("end") is not None else item.get("t1", s + 0.25))
        if e < s:
            e = s + 0.05
        norm_asr.append({"word": w, "start": s, "end": e})

    if not norm_asr:
        return []

    s_keys = [_norm_token(t) for t in script_tokens]
    a_keys = [_norm_token(x["word"]) for x in norm_asr]

    matcher = difflib.SequenceMatcher(None, s_keys, a_keys, autojunk=False)
    aligned: list[dict[str, Any]] = []
    total_start = norm_asr[0]["start"]
    total_end = norm_asr[-1]["end"]

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        s_count = i2 - i1
        if s_count <= 0:
            continue
        if tag == "equal":
            for k in range(s_count):
                a = norm_asr[j1 + k]
                aligned.append({
                    "word": script_tokens[i1 + k],
                    "start": round(a["start"], 3),
                    "end": round(a["end"], 3),
                })
        else:
            if j2 > j1:
                span_start = norm_asr[j1]["start"]
                span_end = norm_asr[j2 - 1]["end"]
            else:
                prev_end = aligned[-1]["end"] if aligned else total_start
                next_start = norm_asr[j1]["start"] if j1 < len(norm_asr) else total_end
                span_start = prev_end
                span_end = max(next_start, prev_end + 0.12 * s_count)
            span_dur = max(0.06 * s_count, span_end - span_start)
            weights = [max(2, len(_norm_token(t)) or len(t)) for t in script_tokens[i1:i2]]
            w_sum = float(sum(weights))
            cursor = span_start
            for tok, wt in zip(script_tokens[i1:i2], weights):
                dur = span_dur * (wt / w_sum)
                aligned.append({
                    "word": tok,
                    "start": round(cursor, 3),
                    "end": round(cursor + dur, 3),
                })
                cursor += dur

    # Enforce monotonic non-overlapping timestamps
    for idx in range(1, len(aligned)):
        if aligned[idx]["start"] < aligned[idx - 1]["start"]:
            aligned[idx]["start"] = aligned[idx - 1]["end"]
        if aligned[idx]["end"] <= aligned[idx]["start"]:
            aligned[idx]["end"] = round(aligned[idx]["start"] + 0.06, 3)
    return aligned


def build_balanced_chunks(
    aligned_words: list[dict[str, Any]],
    *,
    max_words: int = 8,
    max_chars: int = 44,
    pause_split: float = 0.42,
) -> list[dict[str, Any]]:
    """Group aligned words into clean 1-2 line chunks respecting sentence punctuation and pauses."""
    if not aligned_words:
        return []

    chunks: list[dict[str, Any]] = []
    cur: list[dict[str, Any]] = []
    cur_chars = 0

    def flush() -> None:
        nonlocal cur, cur_chars
        if not cur:
            return
        text = " ".join(w["word"] for w in cur)
        chunks.append({
            "start": cur[0]["start"],
            "end": cur[-1]["end"],
            "text": text,
            "words": list(cur),
        })
        cur = []
        cur_chars = 0

    for idx, w in enumerate(aligned_words):
        if cur:
            gap = w["start"] - cur[-1]["end"]
            prev_word = cur[-1]["word"]
            ends_sentence = bool(re.search(r"[.!?]$", prev_word))
            ends_clause = bool(re.search(r"[,;:]$", prev_word)) and len(cur) >= max(3, max_words // 2)
            would_exceed = (len(cur) + 1 > max_words) or (cur_chars + 1 + len(w["word"]) > max_chars)
            if gap >= pause_split or ends_sentence or ends_clause or would_exceed:
                flush()
        cur.append(w)
        cur_chars += len(w["word"]) + (1 if len(cur) > 1 else 0)
    flush()
    return chunks


def _load_asr_words(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        if isinstance(data.get("words"), list):
            return data["words"]
        if isinstance(data.get("segments"), list):
            words: list[dict[str, Any]] = []
            for seg in data["segments"]:
                if isinstance(seg.get("words"), list):
                    words.extend(seg["words"])
            return words
    raise ValueError(f"Unsupported ASR JSON format in {path}")


def run_self_test() -> int:
    script = "I had 1,000 credits left, yet typing hi returned HTTP 429."
    asr = [
        {"word": "I", "start": 0.0, "end": 0.12},
        {"word": "had", "start": 0.12, "end": 0.30},
        {"word": "1", "start": 0.30, "end": 0.45},
        {"word": ".000", "start": 0.45, "end": 0.65},
        {"word": "kredits", "start": 0.65, "end": 1.00},
        {"word": "left", "start": 1.00, "end": 1.25},
        {"word": "yet", "start": 1.50, "end": 1.70},
        {"word": "typing", "start": 1.70, "end": 2.05},
        {"word": "high", "start": 2.05, "end": 2.30},
        {"word": "returned", "start": 2.30, "end": 2.65},
        {"word": "HTTP", "start": 2.65, "end": 3.05},
        {"word": "429", "start": 3.05, "end": 3.55},
    ]
    aligned = align_script_words(script, asr)
    assert [w["word"] for w in aligned] == clean_script_tokens(script)
    assert aligned[0]["start"] == 0.0 and aligned[-1]["end"] == 3.55
    chunks = build_balanced_chunks(aligned, max_words=6, max_chars=36)
    assert len(chunks) >= 2
    assert "1,000" in chunks[0]["text"]
    assert "kredits" not in " ".join(c["text"] for c in chunks)
    print(f"[align_captions] self-test passed ({len(aligned)} words -> {len(chunks)} balanced chunks)")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Align clean script text onto ASR word timestamps.")
    parser.add_argument("--script", help="Path to clean human-edited script text file (.txt)")
    parser.add_argument("--asr", help="Path to ASR word timestamps JSON (list or {'words': [...]})")
    parser.add_argument("--out", help="Output path for aligned captions JSON")
    parser.add_argument("--max-words", type=int, default=8, help="Max words per caption chunk (default 8)")
    parser.add_argument("--max-chars", type=int, default=44, help="Max characters per caption chunk (default 44)")
    parser.add_argument("--pause-split", type=float, default=0.42, help="Silence gap (s) that starts a new chunk (default 0.42)")
    parser.add_argument("--self-test", action="store_true", help="Run built-in alignment self-test")
    args = parser.parse_args()

    if args.self_test:
        return run_self_test()
    if not args.script or not args.asr or not args.out:
        parser.error("--script, --asr, and --out are required unless --self-test is passed.")

    script_text = Path(args.script).read_text(encoding="utf-8-sig")
    asr_words = _load_asr_words(Path(args.asr))
    aligned = align_script_words(script_text, asr_words)
    chunks = build_balanced_chunks(
        aligned,
        max_words=args.max_words,
        max_chars=args.max_chars,
        pause_split=args.pause_split,
    )
    payload = {
        "word_count": len(aligned),
        "chunk_count": len(chunks),
        "words": aligned,
        "chunks": chunks,
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[align_captions] Aligned {len(aligned)} words -> {len(chunks)} chunks -> {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
