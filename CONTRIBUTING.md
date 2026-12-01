# Contributing

Thank you for helping teachers spend less time editing and more time teaching.

## Ground rules

1. **No real recordings in the repository.** Tests and examples use media generated on the fly (`shaker_studio.demo`).
   Never commit videos, audio, student data or lesson material you do not own.
2. **Sources are read-only.** A command must never write over or modify its input file.
3. **Local only.** No network calls, telemetry, accounts or bundled binaries. New dependencies need a good reason and an
   MIT-compatible license.
4. **Only claim what is tested.** A new feature comes with a test; documentation describes what the code does today.

## Development setup

```powershell
git clone https://github.com/mohamedshakerali-ctrl/shaker-ai-studio-community
cd shaker-ai-studio-community
python -m venv .venv
.\.venv\Scripts\python -m pip install -e .
.\.venv\Scripts\python -m unittest discover -s tests -v
```

FFmpeg must be on PATH (or set `SHAKER_FFMPEG` / `SHAKER_FFPROBE`). Media tests are skipped when it is missing.
Optional local tests: `SHAKER_TEST_NVENC=1` (NVIDIA GPU) and the whisper.cpp variables listed in `tests/test_transcribe.py`.

## Pull requests

- One topic per pull request; describe what changed and how you tested it (include OS, FFmpeg version and GPU if relevant).
- Keep the style of the existing code: small functions, plain names, a JSON-friendly return value.
- CI must pass on Ubuntu and Windows.
- Right-to-left text: if you touch captions, check an Arabic (or Hebrew, Urdu, Persian) sample visually and say so.

## Reporting bugs

Open an issue with the command you ran, its JSON output, `shaker-studio doctor` output and what you expected.
Please do not attach real recordings of students or anyone who has not agreed to share them.
