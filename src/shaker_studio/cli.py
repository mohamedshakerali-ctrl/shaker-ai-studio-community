"""Command line: python -m shaker_studio <command> ...   (or `shaker-studio` after installation)

Every command prints one JSON report. Source recordings are only read.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys

from . import __version__, captions, demo, encode, ffmpeg, qc, silence, sync, transcribe, vertical


def doctor(_args) -> dict:
    report = {"version": __version__, "python": sys.version.split()[0], "platform": platform.platform()}
    for tool in ("ffmpeg", "ffprobe"):
        try:
            path = ffmpeg.find(tool)
            first = subprocess.run([path, "-hide_banner", "-version"], capture_output=True, text=True, errors="replace").stdout.splitlines()[0]
            report[tool] = {"path": path, "version": first}
        except (ffmpeg.ToolMissing, OSError, IndexError) as error:
            report[tool] = {"error": str(error)}
    if "path" in report["ffmpeg"]:
        filters = subprocess.run([report["ffmpeg"]["path"], "-hide_banner", "-filters"], capture_output=True, text=True, errors="replace").stdout
        report["libass"] = " subtitles " in filters
        choice = encode.pick("auto")
        report["encoder"] = {"name": choice["name"], "ffmpeg": choice["ffmpeg"], "fallbackReason": choice["reason"]}
    report["whisper"] = {k: bool(os.environ.get(k) and os.path.isfile(os.environ[k])) for k in ("SHAKER_WHISPER_CLI", "SHAKER_WHISPER_MODEL")}
    report["ok"] = "path" in report["ffmpeg"] and "path" in report["ffprobe"]
    return report


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="shaker-studio", description="Local educational video automation (SHAKER AI STUDIO - Community Edition).")
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="command", required=True)
    enc = argparse.ArgumentParser(add_help=False)
    enc.add_argument("--encoder", default="auto", choices=["auto", "nvenc", "x264"])

    sub.add_parser("doctor", help="check FFmpeg, libass, NVENC and optional whisper.cpp")

    p = sub.add_parser("sync", help="offset between two recordings of the same session, from their sound")
    p.add_argument("camera"); p.add_argument("screen"); p.add_argument("--window", type=float, default=20.0)

    p = sub.add_parser("silence", parents=[enc], help="detect or remove long pauses")
    p.add_argument("src"); p.add_argument("out", nargs="?", help="omit to only list the pauses")
    p.add_argument("--noise", type=float, default=-32.0, help="dB below which sound counts as silence")
    p.add_argument("--min-pause", type=float, default=0.45); p.add_argument("--pad", type=float, default=0.12)
    p.add_argument("--lufs", type=float, default=-14.0); p.add_argument("--fps", type=int, default=30)
    p.add_argument("--start", type=float, default=0.0); p.add_argument("--seconds", type=float)

    p = sub.add_parser("vertical", parents=[enc], help="9:16 video for Shorts / Reels / TikTok")
    p.add_argument("src"); p.add_argument("out")
    p.add_argument("--mode", default="blur", choices=["blur", "crop"]); p.add_argument("--focus", type=float, default=0.5)
    p.add_argument("--rotate", default="none", choices=["none", "cw", "ccw"])
    p.add_argument("--size", default="1080x1920"); p.add_argument("--fps", type=int, default=30)
    p.add_argument("--start", type=float, default=0.0); p.add_argument("--seconds", type=float)

    p = sub.add_parser("captions", parents=[enc], help="SRT -> short styled captions (.ass/.srt), optionally burned in")
    p.add_argument("srt"); p.add_argument("out", help=".ass or .srt to write")
    p.add_argument("--fixes", help="JSON file {\"wrong words\": \"right words\"}")
    p.add_argument("--keys", default="", help="comma-separated key words to colour")
    p.add_argument("--retime", metavar="SILENCE_REPORT", help="JSON report of `silence` (keptSourceSpans): follow its cuts")
    p.add_argument("--max-words", type=int, default=4); p.add_argument("--max-chars", type=int, default=24)
    p.add_argument("--size", default="1080x1920"); p.add_argument("--font", default="Arial"); p.add_argument("--font-size", type=int, default=72)
    p.add_argument("--color", default="#FFFFFF"); p.add_argument("--key-color", default="#FFC83D"); p.add_argument("--margin", type=int, default=520)
    p.add_argument("--burn", metavar="VIDEO", help="burn the captions into this video"); p.add_argument("--burn-out", metavar="OUT")

    p = sub.add_parser("export", parents=[enc], help="final export (NVENC or x264) with frame-count verification")
    p.add_argument("src"); p.add_argument("out"); p.add_argument("--overwrite", action="store_true")

    p = sub.add_parser("qc", help="automated quality checks")
    p.add_argument("video"); p.add_argument("--size"); p.add_argument("--fps", type=float); p.add_argument("--seconds", type=float)
    p.add_argument("--lufs", type=float, default=-14.0); p.add_argument("--sheet", help="write a contact sheet (.jpg/.png)")

    p = sub.add_parser("transcribe", help="speech to SRT with your local whisper.cpp (optional)")
    p.add_argument("audio"); p.add_argument("out", help="output path without extension")
    p.add_argument("--language", default="auto"); p.add_argument("--words", action="store_true")
    p.add_argument("--cli"); p.add_argument("--model"); p.add_argument("--no-context", action="store_true")

    p = sub.add_parser("demo", parents=[enc], help="generate safe demo media and run the whole pipeline on it")
    p.add_argument("folder")
    return ap


def size(text: str) -> tuple[int, int]:
    w, h = text.lower().split("x")
    return int(w), int(h)


def main(argv: list[str] | None = None) -> int:
    a = parser().parse_args(argv)
    try:
        if a.command == "doctor":
            report = doctor(a)
        elif a.command == "sync":
            report = sync.offset(a.camera, a.screen, a.window)
        elif a.command == "silence":
            if a.out:
                report = silence.remove(a.src, a.out, a.noise, a.min_pause, a.pad, a.lufs, a.fps, a.start, a.seconds, a.encoder)
            else:
                spans = silence.detect(a.src, a.noise, a.min_pause, a.start, a.seconds)
                report = {"source": a.src, "pauses": [list(s) for s in spans], "pauseSeconds": round(sum(e - s for s, e in spans), 2)}
        elif a.command == "vertical":
            report = vertical.make(a.src, a.out, a.mode, a.focus, a.rotate, size(a.size), a.fps, a.start, a.seconds, a.encoder)
        elif a.command == "captions":
            items = captions.read_srt(a.srt)
            words = items if all(len(i["text"].split()) == 1 for i in items) else captions.split_words(items)
            used = []
            if a.fixes:
                with open(a.fixes, encoding="utf-8-sig") as fh:
                    words, used = captions.correct(words, json.load(fh))
            if a.retime:
                with open(a.retime, encoding="utf-8-sig") as fh:
                    words = captions.retime(words, json.load(fh)["keptSourceSpans"])
            keys = [k.strip() for k in a.keys.split(",") if k.strip()]
            chunks = captions.chunks(words, keys, a.max_words, a.max_chars)
            if a.out.lower().endswith(".srt"):
                captions.write_srt(chunks, a.out)
            else:
                w, h = size(a.size)
                captions.write_ass(chunks, a.out, w, h, a.font, a.font_size, a.color, a.key_color, margin_v=a.margin)
            report = {"captions": a.out, "chunks": len(chunks), "corrections": used}
            if a.burn:
                report["burn"] = captions.burn(a.burn, a.out, a.burn_out or os.path.splitext(a.burn)[0] + "_captioned.mp4", a.encoder)
        elif a.command == "export":
            report = encode.export(a.src, a.out, a.encoder, a.overwrite)
        elif a.command == "qc":
            report = qc.check(a.video, size(a.size) if a.size else None, a.fps, a.seconds, a.lufs, sheet=a.sheet)
        elif a.command == "transcribe":
            report = transcribe.transcribe(a.audio, a.out, a.language, a.words, a.cli, a.model, no_context=a.no_context)
        elif a.command == "demo":
            report = demo.run(a.folder, a.encoder)
        else:  # pragma: no cover
            raise SystemExit("unknown command")
    except (ffmpeg.ToolMissing, ffmpeg.FFmpegError, ValueError, FileNotFoundError, FileExistsError, RuntimeError) as error:
        print(json.dumps({"ok": False, "error": str(error)}, ensure_ascii=False))
        return 1
    print(json.dumps(report, indent=1, ensure_ascii=False))
    return 0 if report.get("ok", True) else 2
