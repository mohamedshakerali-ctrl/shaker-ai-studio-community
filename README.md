<p align="center"><img src="assets/banner.svg" alt="SHAKER AI STUDIO - Community Edition" width="100%"></p>

# SHAKER AI STUDIO — Community Edition

**Empowering educators and independent content creators through accessible, open-source video automation tools.**

Created by **Mohamed Shaker**, an English teacher who records lessons with a camera and a tablet screen recorder and
publishes them as full lessons and short vertical reels. This edition contains the general-purpose building blocks of
his private production studio, rewritten to work for any teacher, any language and any recording setup.

Everything runs **locally** through [FFmpeg](https://ffmpeg.org). Nothing is uploaded, there is no telemetry, and your
recordings are only ever read, never modified.

> Status: **alpha (v0.1.0)**. The features below are covered by automated tests (see [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md)).
> Anything not listed there is on the [roadmap](docs/ROADMAP.md), not in the code.

## What it does

| Command | What it is for |
|---|---|
| `sync` | Finds the time offset between two recordings of the same lesson (camera + screen recorder) from their sound, with a confidence and drift check. |
| `silence` | Lists long pauses, or removes them: pauses are shortened (not deleted), with 10 ms fades at each cut and one static gain toward a loudness target (-14 LUFS, true peak ≤ -1 dBFS). The voice is never compressed or equalised. |
| `captions` | Turns an SRT transcript into short, readable caption chunks (Arabic and English never mixed in one chunk), applies your word corrections, colours key vocabulary, follows the pause cuts (`--retime`) and burns them in with libass, so **Arabic letters are joined and right-to-left**. |
| `vertical` | Makes a 1080×1920 (9:16) video for Shorts, Reels and TikTok: `crop` (with a focus point) or `blur` (whole picture over a blurred fill); optional rotation for portrait-in-landscape camera files. |
| `export` | Final export with **NVIDIA NVENC** when it works on your machine (proven with a short real encode), automatic **libx264** fallback otherwise, then a frame-count and decode verification. |
| `qc` | Automated quality checks: size, frame rate, duration, clean decode, loudness, true peak, black letterbox/pillarbox borders, long silences, and a contact sheet of stills for a human look. |
| `transcribe` | Optional: speech to (word-level) SRT with **your own local** [whisper.cpp](https://github.com/ggml-org/whisper.cpp) build and model. Nothing is downloaded by this project. |
| `demo` | Generates safe synthetic media (test patterns and noise "speech", no real person) and runs the whole pipeline on it. |

Every command prints a JSON report, so the tools are easy to script and easy for AI coding agents to drive and check.

## Requirements

- **Python 3.10+** and `numpy`
- **FFmpeg 6 or newer** with `libx264` and `libass` (most full builds have both). It is not bundled: install it yourself.
  - Windows: `winget install Gyan.FFmpeg` (or any build you trust) · Ubuntu/Debian: `sudo apt install ffmpeg`
  - Or point to a specific build with `SHAKER_FFMPEG` and `SHAKER_FFPROBE`.
- Optional: an **NVIDIA GPU** with a driver that your FFmpeg build's NVENC supports. A separate FFmpeg build can be used
  for NVENC only with `SHAKER_FFMPEG_NVENC`.
- Optional: whisper.cpp (`SHAKER_WHISPER_CLI`) and a ggml model (`SHAKER_WHISPER_MODEL`).

See [docs/HARDWARE.md](docs/HARDWARE.md) for tested hardware and Windows notes.

## Install

```powershell
git clone https://github.com/mohamedshakerali-ctrl/shaker-ai-studio-community
cd shaker-ai-studio-community
powershell -ExecutionPolicy Bypass -File install.ps1        # Windows
sh install.sh                                                # Linux / macOS (macOS not yet tested)
```

The installers create a `.venv` inside the project folder only. Then:

```powershell
.\.venv\Scripts\shaker-studio.exe doctor          # FFmpeg, libass, NVENC and whisper.cpp check
.\.venv\Scripts\shaker-studio.exe demo demo-output # full pipeline on synthetic media
```

## A typical lesson-to-reel workflow

```powershell
# 1. how far apart are the camera and the screen recording?
shaker-studio sync camera.mp4 screen.mp4

# 2. tighten the pauses of a 60-second excerpt (writes reel_cut.mp4 and reel_cut.cuts.json)
shaker-studio silence camera.mp4 work\reel_cut.mp4 --start 125 --seconds 60

# 3. 9:16 version (rotate a phone/camera file that was recorded sideways)
shaker-studio vertical work\reel_cut.mp4 work\reel_vertical.mp4 --mode crop --focus 0.5

# 4. captions from a transcript, following the cuts, key words coloured, burned in
shaker-studio transcribe work\reel_cut.mp4 work\words --language ar --words      # optional, needs whisper.cpp
shaker-studio captions work\words.srt work\captions.ass --keys "confusion,storage" --fixes examples\caption-fixes.example.json --burn work\reel_vertical.mp4 --burn-out work\reel_final.mp4

# 5. check it before anyone watches it
shaker-studio qc work\reel_final.mp4 --size 1080x1920 --fps 30 --sheet work\contact_sheet.jpg
```

(If you transcribe the original recording instead of the cut, add `--retime work\reel_cut.cuts.json` to `captions`.)

## Principles

- **Your recordings are read-only.** Every command refuses to write over its source.
- **Local and private.** No network calls, no accounts, no telemetry.
- **Measured, not assumed.** QC reports what it measured and lists what it did *not* check (it cannot listen or read).
- **Honest voice.** Only static gain is applied to speech; the tools contain no voice or face generation.

## Documentation

- [Architecture](docs/ARCHITECTURE.md) · [Hardware and Windows notes](docs/HARDWARE.md) · [Test results](docs/TEST_RESULTS.md) · [Roadmap](docs/ROADMAP.md)
- [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Code of Conduct](CODE_OF_CONDUCT.md) · [Changelog](CHANGELOG.md)

## How it is built

The project is developed with the help of [Claude Code](https://claude.com/claude-code): it was used to extract and
rewrite these components from the private studio, to write the tests, and to investigate problems (for example the
FFmpeg 9.1 AAC encoder hang described in [docs/HARDWARE.md](docs/HARDWARE.md)). Every change is reviewed and tested
before it is merged.

## License

[MIT](LICENSE) © 2026 Mohamed Shaker. FFmpeg, whisper.cpp and any models are separate projects under their own
licenses and are not distributed with this repository.
