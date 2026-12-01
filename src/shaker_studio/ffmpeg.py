"""Find and run FFmpeg / ffprobe. Nothing is downloaded and PATH is never changed.

Lookup order for each tool: the environment variable SHAKER_FFMPEG / SHAKER_FFPROBE, then PATH.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from fractions import Fraction
from functools import lru_cache

import numpy as np


class ToolMissing(RuntimeError):
    """FFmpeg or ffprobe could not be found."""


class FFmpegError(RuntimeError):
    """FFmpeg returned an error."""


def find(name: str) -> str:
    """Path of 'ffmpeg' or 'ffprobe'."""
    var = "SHAKER_" + name.upper()
    env = os.environ.get(var)
    if env:
        if os.path.isfile(env):
            return env
        raise ToolMissing(f"{var} points to a missing file: {env}")
    path = shutil.which(name)
    if not path:
        raise ToolMissing(f"{name} was not found. Install FFmpeg and put it on PATH, or set {var}.")
    return path


def run(args: list[str], ffmpeg: str | None = None, check: bool = True, cwd: str | None = None) -> subprocess.CompletedProcess:
    p = subprocess.run([ffmpeg or find("ffmpeg"), "-hide_banner", "-nostats", *args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", cwd=cwd, stdin=subprocess.DEVNULL)
    if check and p.returncode:
        raise FFmpegError("ffmpeg failed:\n" + p.stderr[-1500:])
    return p


@lru_cache(maxsize=8)
def major_version(ffmpeg: str) -> int:
    out = subprocess.run([ffmpeg, "-hide_banner", "-version"], capture_output=True, text=True, errors="replace").stdout
    m = re.search(r"version\s+n?(\d+)\.", out)
    return int(m.group(1)) if m else 0


def filter_script_args(script_path: str, ffmpeg: str | None = None) -> list[str]:
    """Arguments that load a filter graph from a file (the option changed in FFmpeg 7)."""
    ff = ffmpeg or find("ffmpeg")
    if major_version(ff) >= 7:
        return ["-/filter_complex", script_path]
    return ["-filter_complex_script", script_path]


def probe(path: str) -> dict:
    """Size, frame rate, duration and stream presence of a media file."""
    out = subprocess.run([find("ffprobe"), "-v", "error", "-show_entries",
                          "stream=codec_type,width,height,avg_frame_rate,r_frame_rate:format=duration", "-of", "json", path],
                         capture_output=True, text=True, check=True).stdout
    info = json.loads(out)
    streams = info.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    fps = 0.0
    if video:
        for key in ("avg_frame_rate", "r_frame_rate"):
            rate = video.get(key, "0/0")
            if rate and not rate.endswith("/0"):
                fps = float(Fraction(rate))
                break
    return {
        "hasVideo": video is not None,
        "hasAudio": any(s.get("codec_type") == "audio" for s in streams),
        "width": int(video["width"]) if video else 0,
        "height": int(video["height"]) if video else 0,
        "fps": round(fps, 3),
        "seconds": float(info.get("format", {}).get("duration", 0.0) or 0.0),
    }


def _number(text: str) -> float:
    return float("-inf") if "inf" in text else float(text)


def loudness(path: str, ffmpeg: str | None = None, extra: list[str] | None = None) -> tuple[float, float]:
    """Integrated loudness (LUFS) and true peak (dBFS) with the EBU R128 meter."""
    p = run([*(extra or []), "-i", path, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"], ffmpeg)
    i = re.findall(r"\bI:\s+(-?[\d.]+|-?inf) LUFS", p.stderr)
    pk = re.findall(r"Peak:\s+(-?[\d.]+|-?inf) dBFS", p.stderr)
    if not i or not pk:
        raise FFmpegError("no loudness reading (does the file have sound?)")
    return _number(i[-1]), _number(pk[-1])


def audio_samples(path: str, rate: int = 8000, ffmpeg: str | None = None) -> np.ndarray:
    """Mono float samples of the first audio stream."""
    raw = subprocess.run([ffmpeg or find("ffmpeg"), "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", str(rate), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(np.float64)


def frame(path: str, t: float, width: int, height: int, ffmpeg: str | None = None) -> np.ndarray:
    """One RGB frame at time t, scaled to width x height."""
    raw = subprocess.run([ffmpeg or find("ffmpeg"), "-v", "error", "-ss", f"{max(0.0, t):.3f}", "-i", path, "-frames:v", "1",
                          "-vf", f"scale={width}:{height}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    if len(raw) < width * height * 3:
        raise FFmpegError(f"no frame at {t:.2f}s in {path}")
    return np.frombuffer(raw[: width * height * 3], np.uint8).reshape((height, width, 3))
