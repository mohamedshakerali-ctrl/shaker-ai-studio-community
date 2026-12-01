"""Vertical 9:16 video (Shorts, Reels, TikTok) from any recording. The source is only read.

mode "crop": fill the frame and crop; `focus` (0 = left/top, 1 = right/bottom) keeps the teacher in view.
mode "blur": the whole picture fitted in the middle over a blurred, darkened copy of itself (nothing is cut off).
rotate: "cw" or "ccw" for a camera that recorded a portrait scene in landscape.
"""
from __future__ import annotations

import os

from . import encode, ffmpeg

ROTATE = {"none": "", "cw": "transpose=1,", "ccw": "transpose=2,"}


def build_filter(width: int, height: int, mode: str, focus: float, out_w: int, out_h: int, rotate: str, fps: int) -> str:
    if mode not in ("crop", "blur"):
        raise ValueError("mode must be crop or blur")
    if rotate not in ROTATE:
        raise ValueError("rotate must be none, cw or ccw")
    if rotate != "none":
        width, height = height, width
    focus = min(1.0, max(0.0, focus))
    head = f"[0:v]{ROTATE[rotate]}fps={fps},setsar=1"
    if mode == "crop":
        if width / height > out_w / out_h:   # wider than the target: fit the height, crop the sides
            sw, sh = int(round(width * out_h / height / 2)) * 2, out_h
        else:                                # taller: fit the width, crop top and bottom
            sw, sh = out_w, int(round(height * out_w / width / 2)) * 2
        x, y = int((sw - out_w) * focus), int((sh - out_h) * focus)
        return f"{head},scale={sw}:{sh}:flags=lanczos,crop={out_w}:{out_h}:{x}:{y},format=yuv420p[v]"
    return (f"{head},split[a][b];"
            f"[a]scale={out_w}:{out_h}:force_original_aspect_ratio=increase,crop={out_w}:{out_h},boxblur=24:2,eq=brightness=-0.08[bg];"
            f"[b]scale={out_w}:{out_h}:force_original_aspect_ratio=decrease:flags=lanczos[fg];"
            f"[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1,format=yuv420p[v]")


def make(src: str, out: str, mode: str = "blur", focus: float = 0.5, rotate: str = "none", size: tuple[int, int] = (1080, 1920),
         fps: int = 30, start: float = 0.0, seconds: float | None = None, prefer: str = "auto") -> dict:
    info = ffmpeg.probe(src)
    if not info["hasVideo"]:
        raise ValueError("the source has no video")
    if os.path.abspath(src) == os.path.abspath(out):
        raise ValueError("the output must not be the source")
    graph = build_filter(info["width"], info["height"], mode, focus, size[0], size[1], rotate, fps)
    window = (["-ss", f"{start:.3f}"] if start else []) + (["-t", f"{seconds:.3f}"] if seconds else []) + ["-i", src]
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    maps = ["-filter_complex", graph, "-map", "[v]"] + (["-map", "0:a:0"] if info["hasAudio"] else [])
    report = encode.encode(window, out, encode.pick(prefer), maps, prefer)
    result = ffmpeg.probe(out)
    report.update({"video": out, "mode": mode, "width": result["width"], "height": result["height"], "outputSeconds": round(result["seconds"], 2)})
    return report
