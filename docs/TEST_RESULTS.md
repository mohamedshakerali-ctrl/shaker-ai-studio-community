# Test results

Only real runs are listed. Hosted CI has **not** run yet (the repository is not public yet); its results will be
added here after the first run.

## 2026-12-01 — Windows 11, RTX 5060 Laptop GPU (author's machine)

Setup: Python 3.12.14, numpy 2.3.5, FFmpeg 9.1 essentials (`SHAKER_FFMPEG`), FFmpeg 8.1.3 for NVENC
(`SHAKER_FFMPEG_NVENC`), NVIDIA driver 591.91.

| Run | Result |
|---|---|
| `python -m unittest discover -s tests -v` with `SHAKER_TEST_NVENC=1` | **27 / 27 passed** (121 s) |
| `tests/test_transcribe.py` with whisper.cpp (CUDA) + ggml-large-v3, on a speech file synthesised locally with Windows SAPI | **1 / 1 passed** |
| `pip install -e .` in a fresh virtual environment, then `shaker-studio --version` and `silence` | passed |
| `shaker-studio demo` (sync → pause removal → vertical → captions → QC) | QC ok; offset found 1.500 s (expected 1.5 s) |
| `examples/lesson-to-reel.ps1` on demo media | QC ok; contact sheet checked by eye: English and Arabic captions readable, Arabic joined right-to-left, key word coloured |

What the tests cover: SRT parsing, corrections, chunking, Arabic/Latin key-word matching, retiming, ASS output;
sync offset and confidence; pause detection, removal, duration and true peak; 9:16 crop and blur without borders;
caption burn-in position; x264 export frame count and refusal to overwrite; NVENC export; QC passes a good file and
flags letterbox borders, loud peaks and wrong size; CLI doctor and JSON errors.

## Failures found and fixed during testing

- **AAC mono hang (FFmpeg 9.1 essentials, Windows):** every encode with mono audio at 192 kb/s never finished; stereo
  works. Fixed by always encoding stereo AAC. See [HARDWARE.md](HARDWARE.md).
- Key-word matching across two tokens reported the word one token early; fixed and covered by a test.
- The demo's screen recording ended before the last sync window; the demo now records the full session.

## Not verified yet

- GitHub Actions on Ubuntu and Windows (FFmpeg 6.x on Ubuntu uses the older `-filter_complex_script` option path).
- macOS, AMD/Intel GPUs, long recordings (> 10 minutes) through this edition.
- Real lesson footage through this edition (the private studio's version of the same algorithms is used on real
  lessons; this rewrite has only been run on synthetic media).
- Sound was measured (loudness, peak), not listened to.
