# Audio Mixing, Auto-Ducking, Pause Cutting & Real Footage Guide

This guide covers post-production audio engineering (`scripts/audio_mix.py`) and embedding real screen recordings, camera footage, or talking-head clips inside programmatic `kinearc` compositions.

> Requires `ffmpeg` and `ffprobe` on `PATH`. Zero extra Python packages required.

---

## 1. Automated Mixing, Auto-Ducking & SFX Sync (`scripts/audio_mix.py mix`)

Instead of manually balancing volume automation curves in a GUI editor, render your clean programmatic visuals first and run `audio_mix.py mix` to copy the video stream **losslessly (`-c:v copy`)** while producing a broadcast-ready `320kbps` AAC stereo mix.

### Capabilities
* **Auto-Looping & Fade-Out BGM:** Automatically loops background music if shorter than `--video`, trims cleanly to exact video length, and applies a smooth `--fade_out`.
* **Automatic Sidechain Ducking:** Whenever `--voice` audio is present, `sidechaincompress` automatically lowers `--bgm` during speech and swells it cleanly back up during pauses/CTA endings.
* **Frame-Accurate SFX Placement (`--sfx cues.json`):** Places timestamped sound effects (`whoosh`, `pop`, `click`, `impact`) at exact second offsets via `adelay` without distorting peaks (`alimiter=limit=0.95`).
* **Duration Lock:** Pads trailing silence cleanly so shorter voiceovers or SFX tracks never truncate your final MP4 video length.

### SFX Cues Schema (`cues.json`) & Scene Matching
```json
[
  { "file": "sfx/sub_impact.wav", "time": 0.00, "volume": 0.90, "pan": 0.0, "room": 0.16, "tilt_db": -2.2, "cutoff_hz": 7800.0, "sub_boost": 1.24 },
  { "file": "sfx/air_swish_fast.wav", "time": 2.45, "volume": 0.75, "pan": -0.35, "room": 0.05, "tilt_db": 1.8, "cutoff_hz": 17200.0 },
  { "file": "sfx/ui_tap_02.wav", "time": 6.10, "volume": 0.85, "pitch": 1.02 }
]
```
*(Tip: `python scripts/kinearc_cli.py autocue` automatically analyzes each scene HTML's material `crystal`/`paper-wood`/`metal`/`deep-space`, luminance, and color temperature — or reads `// @scene-audio material=... temp=... space=...` — to populate per-cue `room`, `tilt_db`, `cutoff_hz`, and `sub_boost`.)*

### Reference Audio Extractor & SFX Pack Remaker (`extract-audio`)
Extract the spectral DNA, dynamic silence ratio, isolated onset stems, and a custom copyright-clean remade SFX pack from any reference video or audio file:
```bash
python "<skill_dir>/scripts/kinearc_cli.py" extract-audio --input reference.mp4 --out_dir .kinearc_analysis/audio
# Optional: switch bundled SFX pack style directly (airy-clean, tactile-wood, crisp-glass, cinematic-sub)
python "<skill_dir>/scripts/kinearc_cli.py" sfx-pack --style airy-clean
```

### Command Usage
```bash
# Full mix: Rendered MP4 + Voiceover + Auto-Ducked BGM + SFX cues
python "<skill_dir>/scripts/audio_mix.py" mix \
  --video render_4k.mp4 \
  --voice voiceover.wav \
  --bgm soundtrack.mp3 \
  --sfx cues.json \
  --out final_master_4k.mp4 \
  --voice_vol 1.0 --bgm_vol 0.35 --fade_out 1.5

# Mix keeping original audio already inside --video (e.g. screen demo audio)
python "<skill_dir>/scripts/audio_mix.py" mix \
  --video render_with_ui_audio.mp4 --bgm soundtrack.mp3 --keep_video_audio --video_vol 0.9 --out final.mp4
```

| Flag | Default | Purpose |
| :--- | :--- | :--- |
| `--video` | optional | Input video MP4 (stream-copied losslessly without re-encoding pixels). |
| `--voice` | optional | Narration / voiceover track; triggers BGM sidechain ducking when paired with `--bgm`. |
| `--bgm` | optional | Background music track (auto-looped to video length). |
| `--sfx` | optional | Path to `cues.json` (`[{"file", "time", "volume"}]`). |
| `--out` | required | Output `.mp4` (or `.wav`/`.m4a`/`.aac` if no `--video`). |
| `--voice_vol`, `--bgm_vol`, `--sfx_vol`, `--video_vol` | `1.0`, `0.35`, `1.0`, `1.0` | Linear gain multipliers per bus. |
| `--fade_out` | `1.5` | Seconds of smooth BGM fade-out at video end. |
| `--voice-polish` | `false` | AI-vocoder & broadcast post-clean on narration (`85Hz–11.2kHz` band, gentle `afftdn`, soft noise gate in pauses, warm EQ & vocal compression). |
| `--sfx-duck` | `false` | Sidechain-duck the SFX bus slightly under narration so speech always stays front-and-center. |
| `--loudnorm` | `false` | Final EBU R128 mastering (`-14 LUFS`, True Peak `<= -1.0 dBFS` enforced via `-1.72 dBFS` brickwall `alimiter` before AAC encode). |
| `--duration` | optional | Explicit output length (seconds) when mixing fast audio-only preview tracks (`.mp3` / `.wav`) without `--video`. |
| `--keep_video_audio` | `false` | Preserve and mix original audio track from `--video`. |

### Mixing & Sound-Design Guardrails
- **"See it -> Hear it" Motivation Rule:** Every SFX cue in `cues.json` must correspond to a visible action, camera cut, or UI event. Never sprinkle random unmotivated ticks or whooshes over still frames.
- **Whisper-Quiet Room Ambience:** Keep continuous room-tone or ambience beds at `volume: 0.04-0.05` (roughly `-30 dB` under narration) so viewers feel space without fatigue.
- **Local Audio AI Strengths vs Limits:** Local sound models are good at dry tactile foley (keyboard typing, stamps, camera shutters, switches, paper wipes, footsteps) but struggle with natural human vocalizations (laughs, sighs) and shrill high-pitched chimes. Skip forced AI vocal reactions rather than shipping uncanny clips.
- **Outro Tail & Clean Fade:** Pad the video timeline `+1.5s to +1.8s` past the last spoken word with `--fade_out 1.5` so narration and BGM resolve cleanly instead of cutting off abruptly.

### Effects over Music (No Narration)
`sfx-balance` sets each cue against the music that plays under it and mixes both. Building and placing the effects: `references/sound-effects.md`. How the levels were found: `references/song-from-reference.md`, section 5.

### Lessons for Narrated Shorts
Learned on a finished two-language short. The numbers are starting points; the listening check decides.

- **Pictures follow the voice.** Record the narration in one piece and never cut or stretch it to fit a shot. Move shot boundaries to the word times instead.
- **Few sounds, each with a job.** One version with about 100 cues felt overdone; the approved one had 46 for the same pictures. Keep the big hits, one sound per visible action, and let evidence shots stay almost silent.
- **Balance by the speech band.** Compare voice and background between 300 and 4000 Hz in 0.4 s windows while someone speaks. Treat less than 3.5 dB of difference as a failure and give key words more room. Loud hits can keep their weight below 200 Hz, where they do not cover words.
- **Phone speakers drop bass.** A boom that lives below 150 Hz disappears on a phone. Add quiet harmonics between 200 and 2000 Hz.
- **Soften small sharp sounds.** Clicks, rope and ticks tire the ear when most of their energy sits above 2 kHz. Filter those and leave glass and debris bright.
- **One room, one reverb.** Send every effect in a location to the same short reverb so sounds from different sources belong together.
- **Line up the peak.** Many clips start 40 to 150 ms before their loudest point. Place that peak on the hit frame, not the start of the file.
- **One piece of music.** A single track that runs through the story worked better than changing music at each act. Duck it under speech, drop it for one beat before the main reveal, and end on the track's own ending.
- **Cut to the beat grid.** Measure the track's BPM and phase, then nudge cuts and hits to the nearest beat fraction. Take camera shake and sound times from the same list of hits.
- **Local sound models need length.** Requests under 2 s tend to return a click. Ask for 3 to 4 s, trim, and save the prompt and seed. Do not run it beside a GPU render on an 8 GB card.
- **Licensed music.** There is no safe number of seconds for copyrighted songs. Use tracks with a clear license, put the required credit in every platform's caption, and upload privately first so a claim shows up before release.

Check the finished file, not the stems:

```bash
python scripts/kinearc_cli.py speech-check --video out/final.mp4 --script script.txt --lang en
```

It transcribes the final mix and exits with an error when a run of scripted words is missing, whether the narration was cut or covered by effects.

---

## 2. Dead-Air & Pause Cutting (`scripts/audio_mix.py cut-pauses`)

Clean up hesitant pauses in recorded voiceovers or talking-head footage **before** animating visuals or captions around them:

```bash
# 1. Detect silences quieter than -32 dB lasting >= 0.45s, save JSON + trimmed clip
python "<skill_dir>/scripts/audio_mix.py" cut-pauses \
  --input raw_recording.mp4 \
  --out tight_recording.mp4 \
  --cuts_json cuts.json \
  --threshold -32 --min_silence 0.45 --pad 0.08
```

* Writes `cuts.json` with `original_duration` and `keep_segments: [{"start": ..., "end": ...}, ...]`.
* Works on both audio-only files (`.wav`, `.mp3`, `.m4a`) and `.mp4` video+audio clips (using trim+concat).
* Use `tight_recording.mp4` duration & timestamps directly to schedule Remotion `<Sequence>` beats and kinetic captions!

### Interactive Waveform & Audio Controls (`kinearc_ui.py` — `Audio & Out` Tab)
When launching `scripts/kinearc_ui.py` with `--voice`, `--bgm`, `--sfx`, and/or a video render (`clone.mp4`), the timeline automatically renders real audio waveform peaks alongside clickable `--sfx` (`cues.json`) markers, and the **`Audio & Out`** drawer tab exposes live controls:
* **`Trim Pauses (cut-pauses)`:** Runs `audio_mix.cmd_cut_pauses` (`-32 dB`, `0.45s` min silence, `0.08s` pad), saving `<stem>_tight*` + `*_cuts.json` into `.kinearc_analysis/renders/` and refreshing the active voice waveform.
* **`Auto-Duck Mix (audio_mix)`:** Mixes configured tracks with live `Voice Volume`, `BGM Duck Volume`, `Video Audio Volume`, `Include original video audio`, and `BGM Fade-out (s)` controls, outputting the finished media into `.kinearc_analysis/renders/`.

---

## 3. Compositing Screen Recordings & Footage Inside Motion Graphics

SaaS promos and explainers feel 10× more authentic when **real product UI recordings** sit inside stylized animated device bezels with smooth camera zooms.

### Remotion: Always Use `<OffthreadVideo>` for Renders
Never use HTML `<video>` for headless Remotion renders (`<video>` drops frames under seek pressure). Use `<OffthreadVideo>` from `'remotion'`:

```tsx
import { OffthreadVideo, staticFile, interpolate, useCurrentFrame } from 'remotion';

export const ScreenMockupScene: React.FC = () => {
  const frame = useCurrentFrame();
  // Smooth focus zoom into top-right feature panel between frame 40 and 85
  const zoom = interpolate(frame, [40, 85], [1, 1.38], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });
  const panX = interpolate(frame, [40, 85], [0, -180], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });

  return (
    <div style={{
      width: 1440, height: 860, borderRadius: 24, overflow: 'hidden',
      boxShadow: '0 40px 100px rgba(0,0,0,0.45)', border: '2px solid rgba(255,255,255,0.14)',
    }}>
      <div style={{ transform: `scale(${zoom}) translateX(${panX}px)`, transformOrigin: 'center center', width: '100%', height: '100%' }}>
        <OffthreadVideo
          src={staticFile('demo_recording.mp4')}
          startFrom={60}
          playbackRate={1.25}
          muted
          style={{ width: '100%', height: '100%', objectFit: 'cover' }}
        />
      </div>
    </div>
  );
};
```

### Best Practices for Screen Recordings & Footage
1. **Normalize FPS before compositing:** If mixing a variable-framerate (`VFR`) phone/OBS recording into a 60fps project, transcode to constant 60fps first via FFmpeg:
   `ffmpeg -i obs_raw.mp4 -vf "fps=60" -c:v libx264 -crf 16 -pix_fmt yuv420p demo_cfr60.mp4`
2. **Loudness Normalization for Raw Mic Audio:** Apply EBU R128 loudness normalization before final mix so voiceovers sit consistently around `-14 LUFS`:
   `ffmpeg -i vo_raw.wav -af loudnorm=I=-14:TP=-1.5:LRA=7 vo_norm.wav`
3. **Device Frames & Depth:** Pair `<OffthreadVideo>` with subtle macOS window chrome or phone mockup bezels, `perspective(1200px) rotateY(...)` entrances, and floating highlight cursor/callouts synced to video timestamps.
