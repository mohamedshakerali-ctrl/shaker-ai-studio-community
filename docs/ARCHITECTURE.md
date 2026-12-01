# Architecture

A small Python package that drives FFmpeg. Each module does one job, takes file paths and plain options, and returns a
JSON-serialisable report. The command line (`cli.py`) is a thin layer over the modules.

```mermaid
flowchart LR
    CAM[camera.mp4] --> SYNC[sync]
    SCR[screen.mp4] --> SYNC
    CAM --> SIL[silence]
    SIL -->|cut video| VERT[vertical]
    SIL -->|.cuts.json| CAP[captions]
    TR[transcribe<br/>optional whisper.cpp] -->|word SRT| CAP
    VERT --> CAP
    CAP -->|burned-in video| EXP[export]
    EXP --> QC[qc]
```

| Module | Responsibility | Depends on |
|---|---|---|
| `ffmpeg.py` | find FFmpeg/ffprobe (env var or PATH), run it, probe, loudness (EBU R128), read samples and frames | numpy |
| `encode.py` | NVENC test encode and fallback to libx264; shared encode step with automatic retry; verified export | ffmpeg |
| `sync.py` | FFT cross-correlation of the two sound tracks at three points; confidence = peak / next-best peak | ffmpeg, numpy |
| `silence.py` | `silencedetect` → frame ranges to keep → one filter graph (select + atrim/afade/concat + static gain) | ffmpeg, encode |
| `captions.py` | SRT parse/write, corrections, chunking, key words, retiming, ASS styling, libass burn-in | encode |
| `vertical.py` | 9:16 filter graphs (crop with focus, blur fill), optional transpose | encode |
| `qc.py` | probe, decode, loudness, borders (edge strips vs. picture centre), long silences, contact sheet (FFmpeg `tile`) | ffmpeg, silence |
| `transcribe.py` | 16 kHz WAV extraction and whisper.cpp call | ffmpeg |
| `demo.py` | synthetic media and an end-to-end run | all |

## Design decisions

- **FFmpeg is an external program, not a library.** It is called with argument lists (no shell). This keeps the
  project MIT-licensed and lets users pick their own build (GPL or LGPL, with or without NVENC).
- **Long filter graphs go through a script file**, loaded with `-/filter_complex` on FFmpeg 7+ and
  `-filter_complex_script` on older versions, so Windows command-line limits are never hit.
- **Frame-accurate cuts.** Pause removal works on frame numbers after an `fps` filter, and the audio is cut at the
  same frame boundaries, so picture and sound stay in sync after any number of cuts.
- **Static gain only.** Speech is never compressed; the gain is the smaller of "reach the target loudness" and
  "keep the true peak at -1 dBFS".
- **Right-to-left text via libass.** FFmpeg's `drawtext` does not shape Arabic; libass with FriBidi/HarfBuzz does.
  Chunks never mix scripts, which keeps bidirectional lines readable.
- **Writes are atomic.** Encodes go to `<out>.part.mp4` and are renamed only after FFmpeg succeeds.

## What is deliberately not here

The private studio also contains brand-specific motion graphics (HyperFrames compositions), a multi-agent router for
Claude Code and Codex, a project memory system, and the creator's own style rules and assets. Those depend on private
material or on one person's workflow and are not part of this edition. See the [roadmap](ROADMAP.md) for parts that
may be generalised later.
