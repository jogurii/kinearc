# Live Trend Research & Viral DNA Reverse-Engineering (`kinearc trend`)

Use `kinearc trend` when brainstorming high-retention short-form video ideas (Indonesia + Global) or reverse-engineering the pacing, WPM, and sound rhythm of a winning reference Short/Reel.

---

## 1. Live Trend Radar (Zero Paid APIs)

Scans live Google Trends RSS (`ID`, `US`, etc.), Wikipedia Top-Read daily demand, and Hacker News high-engagement science/tech stories, scoring each topic on **3D visualizability & curiosity gap**:

```bash
# Scan Indonesia + US live trends and save top scored ideas
python scripts/kinearc_cli.py trend scan --geos ID,US --limit 10 --out .kinearc_analysis/ideas.json
```

**How to turn a raw trend into a viral `storyboard.json`:**
1. Pick a high-`visual_score` topic (`>= 7`) or combine a trending news hook with an evergreen *How It Works* mechanism (e.g., trending flight incident → *"Why Airplane Windows Have a Tiny Hole"*).
2. Pick one visual style profile from `references/styles/` and follow the 4-gate workflow in `references/design-system.md`.
3. Never copy a news headline verbatim as the hook—reframe it into a **visual paradox or physical mechanism** you can show in 3D within 2 seconds.

---

**Facts come from the source itself.** When the owner wants live information, take it from the official page, database, repository or API and note the time you read it. News articles can point to a source but do not replace it.

---

## 2. Viral Reference DNA Deconstructor (`kinearc trend analyze`)

Clone the **pacing, cut rhythm, speaking speed (WPM), and SFX density** of any viral Short onto your own original topic (never copy copyrighted visuals/scripts):

```bash
# Step 1 (optional): download a reference Short with yt-dlp (ask user first)
# Step 2: extract exact shot lengths, WPM, transcript & SFX onset density
python scripts/kinearc_cli.py trend analyze reference_short.mp4 --out-dir .kinearc_analysis/viral_dna --lang auto
```

Outputs `.kinearc_analysis/viral_dna/viral_dna.json`:
- `visual_pacing`: `hard_cuts`, `avg_shot_sec`, `first_cut_sec` (copy this exact cut cadence into your `storyboard.json` beats!)
- `narration_dna`: `wpm` (e.g. `165 WPM` → set `rate: "+10%"`), `word_count`, full word-aligned transcript
- `audio_dna`: top onset SFX events + interactive audition page (`ref_sfx/index.html`) so you can design matching original SFX with `kinearc sfx batch` / `kinearc sfx layer`.
