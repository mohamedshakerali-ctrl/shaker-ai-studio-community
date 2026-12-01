"""Export encoding: NVIDIA NVENC when it works on this machine, libx264 otherwise, then a verified export.

NVENC is proven with a short real encode before it is used. A separate FFmpeg build for NVENC can be named
with SHAKER_FFMPEG_NVENC (useful when the newest FFmpeg needs a newer GPU driver than the one installed).
"""
from __future__ import annotations

import os
import subprocess
import time

from . import ffmpeg

NVENC_ARGS = ["-c:v", "h264_nvenc", "-preset", "p5", "-tune", "hq", "-rc", "vbr", "-cq", "23", "-b:v", "0",
              "-maxrate", "25M", "-bufsize", "50M", "-spatial-aq", "1", "-aq-strength", "8", "-rc-lookahead", "32",
              "-bf", "3", "-profile:v", "high", "-pix_fmt", "yuv420p", "-g", "60"]
X264_ARGS = ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-profile:v", "high", "-pix_fmt", "yuv420p", "-g", "60"]
# Stereo output on purpose: the native AAC encoder of some FFmpeg 9.x builds never finishes a mono stream at 192 kb/s
# (seen with 9.1 essentials on Windows, 2026-12-01). Mono speech is simply copied to both channels.
AUDIO_ARGS = ["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]


def x264(reason: str | None = None) -> dict:
    return {"name": "libx264", "ffmpeg": ffmpeg.find("ffmpeg"), "args": list(X264_ARGS), "reason": reason}


def nvenc_ffmpeg() -> str:
    env = os.environ.get("SHAKER_FFMPEG_NVENC")
    if env:
        if not os.path.isfile(env):
            raise ffmpeg.ToolMissing("SHAKER_FFMPEG_NVENC points to a missing file: " + env)
        return env
    return ffmpeg.find("ffmpeg")


def pick(prefer: str = "auto") -> dict:
    """prefer: auto, nvenc or x264. Returns {name, ffmpeg, args, reason}."""
    if prefer not in ("auto", "nvenc", "x264"):
        raise ValueError("prefer must be auto, nvenc or x264")
    if prefer == "x264":
        return x264("x264 requested")
    ff = nvenc_ffmpeg()
    try:
        test = subprocess.run([ff, "-v", "error", "-f", "lavfi", "-i", "color=size=1280x720:rate=30:duration=0.2", *NVENC_ARGS,
                               "-f", "null", "-"], capture_output=True, text=True, errors="replace", timeout=60)
        ok, reason = test.returncode == 0, " ".join(test.stderr.split())[:300]
    except (OSError, subprocess.TimeoutExpired) as error:
        ok, reason = False, str(error)[:300]
    if ok:
        return {"name": "h264_nvenc", "ffmpeg": ff, "args": list(NVENC_ARGS), "reason": None}
    if prefer == "nvenc":
        raise RuntimeError("NVENC is not available: " + reason)
    return x264("NVENC unavailable: " + reason)


def encode(inputs: list[str], out: str, choice: dict, extra: list[str] | None = None, prefer: str = "auto",
           cwd: str | None = None) -> dict:
    """Run one encode with the chosen encoder; on an NVENC failure in auto mode, retry once with x264."""
    out = os.path.abspath(out)
    part = out + ".part.mp4"

    def attempt(c):
        return subprocess.run([c["ffmpeg"], "-hide_banner", "-v", "error", "-y", *inputs, *(extra or []), *c["args"], *AUDIO_ARGS,
                               "-movflags", "+faststart", part], capture_output=True, text=True, errors="replace",
                              stdin=subprocess.DEVNULL, cwd=cwd)

    started = time.time()
    result = attempt(choice)
    if result.returncode and choice["name"] != "libx264" and prefer == "auto":
        choice = x264("NVENC failed during the encode: " + " ".join(result.stderr.split())[:300])
        started = time.time()
        result = attempt(choice)
    if result.returncode:
        if os.path.exists(part):
            os.remove(part)
        raise ffmpeg.FFmpegError("encode failed:\n" + result.stderr[-1500:])
    os.replace(part, out)
    return {"encoder": choice["name"], "fallbackReason": choice["reason"], "encodeSeconds": round(time.time() - started, 2)}


def count_frames(path: str) -> int:
    p = subprocess.run([ffmpeg.find("ffprobe"), "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                        "stream=nb_read_packets", "-of", "csv=p=0", path], capture_output=True, text=True, check=True)
    return int(p.stdout.strip().strip(","))


def export(src: str, out: str, prefer: str = "auto", overwrite: bool = False) -> dict:
    """Re-encode a finished master for delivery and verify that every frame survived. The master is only read."""
    src, out = os.path.abspath(src), os.path.abspath(out)
    if not os.path.isfile(src):
        raise FileNotFoundError(src)
    if os.path.normcase(src) == os.path.normcase(out):
        raise ValueError("the output must not be the source itself")
    if os.path.exists(out) and not overwrite:
        raise FileExistsError("output exists (use overwrite): " + out)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    report = encode(["-i", src], out, pick(prefer), ["-map", "0:v:0", "-map", "0:a:0?"], prefer)
    decode = ffmpeg.run(["-v", "error", "-i", out, "-f", "null", "-"], check=False)
    frames_in, frames_out = count_frames(src), count_frames(out)
    report.update({"video": out, "MB": round(os.path.getsize(out) / 1e6, 2), "framesIn": frames_in, "framesOut": frames_out,
                   "decodeOk": decode.returncode == 0 and not decode.stderr.strip()})
    if not report["decodeOk"] or frames_in != frames_out:
        raise ffmpeg.FFmpegError(f"verification failed: frames {frames_in} -> {frames_out}, decode ok {report['decodeOk']}")
    return report
