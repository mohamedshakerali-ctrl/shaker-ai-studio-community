"""Automated quality checks on a finished video. Read-only on the video (a contact sheet may be written next to it).

Checked: format (size, frame rate, duration), clean decode, loudness and true peak, black borders at the edges,
long silent stretches, and a contact sheet of still frames for a person to look at.
Not checked: anything that needs eyes or ears - wording, timing of graphics, sound quality.
"""
from __future__ import annotations

import os

import numpy as np

from . import ffmpeg, silence


def borders(path: str, seconds: float, dark: int = 6, content: int = 20, strip: int = 3) -> list[str]:
    """Edges that stay black while the rest of the picture has content (letterbox or pillarbox bars)."""
    found = set()
    for t in (min(1.0, seconds * 0.1), seconds * 0.5, max(0.0, seconds - 0.5)):
        img = _sample(path, t)
        h, w, _ = img.shape
        center = img[h // 4: 3 * h // 4, w // 4: 3 * w // 4]
        if center.mean() < content:
            continue
        for name, sl in (("top", img[:strip]), ("bottom", img[-strip:]), ("left", img[:, :strip]), ("right", img[:, -strip:])):
            if sl.max() < dark:
                found.add(name)
    return sorted(found)


def _sample(path: str, t: float) -> np.ndarray:
    info = ffmpeg.probe(path)
    w, h = info["width"], info["height"]
    scale = 480 / max(w, h)
    sw, sh = max(2, int(w * scale) // 2 * 2), max(2, int(h * scale) // 2 * 2)
    return ffmpeg.frame(path, t, sw, sh).astype(float)


def contact_sheet(path: str, out: str, seconds: float, tiles: int = 8) -> str:
    cols = 4
    rows = (tiles + cols - 1) // cols
    ffmpeg.run(["-v", "error", "-y", "-i", path, "-vf", f"fps={tiles}/{max(seconds, 0.1):.3f},scale=270:-2,tile={cols}x{rows}:padding=4",
                "-frames:v", "1", "-update", "1", out])
    return out


def check(path: str, size: tuple[int, int] | None = None, fps: float | None = None, seconds: float | None = None,
          lufs: float = -14.0, lufs_tolerance: float = 2.0, peak_max: float = -1.0, max_silence: float = 3.0,
          sheet: str | None = None) -> dict:
    info = ffmpeg.probe(path)
    problems, notes = [], []
    if not info["hasVideo"]:
        problems.append("no video stream")
    if size and (info["width"], info["height"]) != tuple(size):
        problems.append(f"size is {info['width']}x{info['height']}, expected {size[0]}x{size[1]}")
    if fps and abs(info["fps"] - fps) > 0.01:
        problems.append(f"frame rate is {info['fps']}, expected {fps}")
    if seconds and abs(info["seconds"] - seconds) > 0.15:
        problems.append(f"duration is {info['seconds']:.2f}s, expected {seconds:.2f}s")
    decode = ffmpeg.run(["-v", "error", "-i", path, "-f", "null", "-"], check=False)
    if decode.returncode or decode.stderr.strip():
        problems.append("decode errors: " + " ".join(decode.stderr.split())[:200])
    result = {"video": path, "width": info["width"], "height": info["height"], "fps": info["fps"], "seconds": round(info["seconds"], 2)}
    if info["hasAudio"]:
        level, peak = ffmpeg.loudness(path)
        result.update({"loudnessLUFS": level, "truePeakDb": peak})
        if peak > peak_max + 0.1:
            problems.append(f"true peak {peak} dBFS is above {peak_max} dBFS")
        if abs(level - lufs) > lufs_tolerance:
            notes.append(f"loudness {level} LUFS is not within {lufs_tolerance} LU of the {lufs} LUFS target")
        quiet = [round(e - s, 2) for s, e in silence.detect(path, -45.0, max_silence)]
        if quiet:
            notes.append(f"{len(quiet)} silent stretch(es) of {max_silence}s or longer: {quiet[:5]}")
    else:
        notes.append("no sound")
    if info["hasVideo"] and info["seconds"] > 0:
        edges = borders(path, info["seconds"])
        if edges:
            problems.append("black border on the " + ", ".join(edges) + " edge(s)")
        if sheet:
            result["contactSheet"] = contact_sheet(path, sheet, info["seconds"])
    result.update({"ok": not problems, "problems": problems, "notes": notes,
                   "notChecked": ["sound was measured, not listened to", "caption wording and graphics need a human look"]})
    return result
