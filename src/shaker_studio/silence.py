"""Pause detection and removal for talking-head and lesson recordings. The source is only read.

Rules: pauses of min_pause seconds or longer are shortened to 2 x pad; a 10 ms audio fade at each cut avoids
clicks; one static gain moves the result toward the loudness target without pushing the true peak over -1 dBFS.
The voice is never compressed or equalised.
"""
from __future__ import annotations

import json
import os
import re

from . import encode, ffmpeg


def _window(start: float, seconds: float | None) -> list[str]:
    args = ["-ss", f"{start:.3f}"] if start else []
    if seconds:
        args += ["-t", f"{seconds:.3f}"]
    return args


def detect(src: str, noise_db: float = -32.0, min_pause: float = 0.45, start: float = 0.0,
           seconds: float | None = None) -> list[tuple[float, float]]:
    """Silent spans (start, end) in seconds, relative to `start`."""
    if seconds is None:
        seconds = ffmpeg.probe(src)["seconds"] - start
    log = ffmpeg.run([*_window(start, seconds), "-i", src, "-vn", "-af",
                      f"highpass=f=80,silencedetect=noise={noise_db}dB:d={min_pause}", "-f", "null", "-"]).stderr
    starts = [max(0.0, float(x)) for x in re.findall(r"silence_start: (-?[\d.]+)", log)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", log)]
    ends += [seconds] * (len(starts) - len(ends))
    return [(round(s, 3), round(min(e, seconds), 3)) for s, e in zip(starts, ends)]


def keep_frames(silences: list[tuple[float, float]], seconds: float, pad: float, fps: int) -> list[tuple[int, int]]:
    """Frame ranges [from, to) to keep."""
    total = int(round(seconds * fps))
    keep, at = [], 0
    for s, e in silences:
        cut_from, cut_to = int(round((s + pad) * fps)), int(round((e - pad) * fps))
        if cut_to - cut_from >= 3:
            if cut_from > at:
                keep.append((at, cut_from))
            at = max(at, cut_to)
    if at < total:
        keep.append((at, total))
    return keep


def remove(src: str, out: str, noise_db: float = -32.0, min_pause: float = 0.45, pad: float = 0.12, lufs: float = -14.0,
           fps: int = 30, start: float = 0.0, seconds: float | None = None, prefer: str = "auto") -> dict:
    """Write `out` with long pauses shortened; returns the cut list and loudness before and after."""
    info = ffmpeg.probe(src)
    if not (info["hasVideo"] and info["hasAudio"]):
        raise ValueError("the source needs both video and sound")
    if os.path.abspath(src) == os.path.abspath(out):
        raise ValueError("the output must not be the source")
    if seconds is None:
        seconds = info["seconds"] - start
    silences = detect(src, noise_db, min_pause, start, seconds)
    keep = keep_frames(silences, seconds, pad, fps)
    if not keep:
        raise ValueError("nothing left to keep")
    window = [*_window(start, seconds), "-i", src]
    measured, peak = ffmpeg.loudness(src, extra=_window(start, seconds))
    gain = round(min(lufs - measured, -1.0 - peak), 1)
    pick = "+".join(f"between(n,{s},{e - 1})" for s, e in keep)
    graph = [f"[0:v]fps={fps},setsar=1,select='{pick}',setpts=N/{fps}/TB,format=yuv420p[v]",
             f"[0:a]asplit={len(keep)}" + "".join(f"[s{i}]" for i in range(len(keep)))]
    for i, (s, e) in enumerate(keep):
        t0, t1 = s / fps, e / fps
        graph.append(f"[s{i}]atrim={t0:.5f}:{t1:.5f},asetpts=PTS-STARTPTS,afade=t=in:d=0.01,"
                     f"afade=t=out:st={max(0.0, t1 - t0 - 0.01):.5f}:d=0.01[c{i}]")
    graph.append("".join(f"[c{i}]" for i in range(len(keep))) + f"concat=n={len(keep)}:v=0:a=1,volume={gain}dB[a]")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    script = out + ".filter.txt"
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(";\n".join(graph))
    choice = encode.pick(prefer)
    enc = encode.encode(window, out, choice, [*ffmpeg.filter_script_args(script, choice["ffmpeg"]), "-map", "[v]", "-map", "[a]"], prefer)
    kept = sum(e - s for s, e in keep) / fps
    after, after_peak = ffmpeg.loudness(out)
    report = {"source": src, "video": out, "start": start, "seconds": round(seconds, 3), "pauses": len(silences),
              "cuts": len(keep) - 1, "removedSeconds": round(seconds - kept, 2), "outputSeconds": round(kept, 2),
              "keptSourceSpans": [[round(start + s / fps, 3), round(start + e / fps, 3)] for s, e in keep],
              "gainDb": gain, "loudnessBefore": measured, "loudnessAfter": after, "peakAfter": after_peak, **enc}
    report["report"] = os.path.splitext(out)[0] + ".cuts.json"   # used by `captions --retime`
    with open(report["report"], "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=1, ensure_ascii=False)
    return report
