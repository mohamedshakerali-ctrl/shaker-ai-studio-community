"""Speech to text with a local whisper.cpp build (optional). Nothing is uploaded and no model is downloaded.

Point to your own whisper.cpp command line tool and ggml model with the arguments or with
SHAKER_WHISPER_CLI and SHAKER_WHISPER_MODEL. Writes <out>.srt (and <out>.json when the build supports -ojf).
"""
from __future__ import annotations

import os
import subprocess
import time

from . import ffmpeg


def _path(value: str | None, var: str) -> str:
    path = value or os.environ.get(var)
    if not path or not os.path.isfile(path):
        raise ffmpeg.ToolMissing(f"set {var} (or pass the path) to an existing file; got {path!r}")
    return path


def transcribe(audio: str, out: str, language: str = "auto", words: bool = False, cli: str | None = None,
               model: str | None = None, threads: int = 8, no_context: bool = False) -> dict:
    """words=True writes one SRT block per word (for caption timing)."""
    cli, model = _path(cli, "SHAKER_WHISPER_CLI"), _path(model, "SHAKER_WHISPER_MODEL")
    out = os.path.abspath(out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    wav = out + ".16k.wav"
    ffmpeg.run(["-v", "error", "-y", "-i", audio, "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", wav])
    args = [cli, "-m", model, "-f", wav, "-l", language, "-osrt", "-of", out, "-t", str(threads)]
    if words:
        args += ["-ml", "1", "-sow"]
    if no_context:
        args += ["-mc", "0"]
    started = time.time()
    p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    srt = out + ".srt"
    if p.returncode or not os.path.isfile(srt):
        raise RuntimeError(f"whisper.cpp failed (exit {p.returncode}):\n" + (p.stderr or p.stdout)[-1200:])
    device = next((line.strip() for line in p.stderr.splitlines() if "CUDA" in line or "using" in line and "backend" in line), "")
    return {"srt": srt, "seconds": round(time.time() - started, 1), "language": language, "device": device[:200]}
