#!/usr/bin/env sh
# SHAKER AI STUDIO - Community Edition: install into a local virtual environment (Linux / macOS).
#   sh install.sh [python3]
# Creates .venv in this folder only. Does not change system settings.
set -e
cd "$(dirname "$0")"
PY="${1:-python3}"
"$PY" -c "import sys; assert sys.version_info >= (3, 10), 'Python 3.10 or newer is needed'"
[ -d .venv ] || "$PY" -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e .
echo
echo "Installed. Check your setup with:"
echo "  .venv/bin/shaker-studio doctor"
command -v ffmpeg >/dev/null 2>&1 || [ -n "$SHAKER_FFMPEG" ] || \
  echo "FFmpeg was not found. Install it (for example: sudo apt install ffmpeg) or set SHAKER_FFMPEG and SHAKER_FFPROBE."
