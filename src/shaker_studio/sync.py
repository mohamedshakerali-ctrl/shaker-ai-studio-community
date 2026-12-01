"""Offset between two recordings of the same session (for example a camera and a screen recorder), from their sound.

screen_time = camera_time + offset. The offset is measured at three places; their spread shows clock drift.
Both files are only read.
"""
from __future__ import annotations

import numpy as np

from . import ffmpeg


def offset(camera: str, screen: str, window: float = 20.0, rate: int = 8000,
           shares: tuple[float, ...] = (0.15, 0.5, 0.82)) -> dict:
    # A first difference acts as a mild high-pass filter and sharpens the correlation peak.
    cam = np.diff(ffmpeg.audio_samples(camera, rate), prepend=0.0)
    scr = np.diff(ffmpeg.audio_samples(screen, rate), prepend=0.0)
    if len(cam) < rate or len(scr) < rate:
        raise ValueError("both recordings need at least one second of sound")
    window = min(window, len(cam) / rate / 3, len(scr) / rate)
    n = int(window * rate)
    size = 1 << int(np.ceil(np.log2(len(scr) + n)))
    spectrum = np.fft.rfft(scr, size)
    energy = np.concatenate([[0.0], np.cumsum(scr ** 2)])
    local = np.sqrt(np.maximum(energy[n:] - energy[:-n], 1e-9))
    points = []
    for share in shares:
        i = int(share * (len(cam) - n))
        w = cam[i:i + n]
        c = np.fft.irfft(spectrum * np.conj(np.fft.rfft(w, size)), size)[:len(local)]
        c = c / (local * np.sqrt((w ** 2).sum()) + 1e-12)
        k = int(np.argmax(c))
        second = np.copy(c)
        second[max(0, k - rate): k + rate] = -1
        points.append({"cameraAt": round(i / rate, 2), "offset": round((k - i) / rate, 4), "match": round(float(c[k]), 3),
                       "overNextBest": round(float(c[k] / max(second.max(), 1e-6)), 2)})
    offsets = [p["offset"] for p in points]
    spread = max(offsets) - min(offsets)
    confident = all(p["overNextBest"] >= 1.5 for p in points) and spread <= 0.1
    return {"camera": camera, "screen": screen, "offset": round(float(np.median(offsets)), 4),
            "spreadSeconds": round(spread, 4), "confident": bool(confident), "windowSeconds": round(window, 2), "points": points}
