"""Safe demonstration media, generated on the spot: no real person, voice or lesson is involved.

camera.mp4  test pattern + "speech" made of noise bursts with pauses between them
screen.mp4  colour bars + the same sound recorded `delay` seconds later, with extra room noise
lesson.srt  a few caption lines in English and Arabic written for this demo
Then `run` sends them through the whole pipeline: sync -> pause removal -> vertical -> captions -> QC.
"""
from __future__ import annotations

import json
import os
import wave

import numpy as np

from . import captions, ffmpeg, qc, silence, sync, vertical

RATE = 48000
DEMO_SRT = """1
00:00:00,300 --> 00:00:01,600
Welcome to today's lesson.

2
00:00:02,400 --> 00:00:03,900
The key word is CONFUSION.

3
00:00:04,600 --> 00:00:06,000
يعني لخبطة وعدم فهم

4
00:00:06,800 --> 00:00:08,200
Let's practise together.
"""


def speech_like(seconds: float, seed: int = 7) -> np.ndarray:
    """Noise bursts of 0.4-1.6 s with pauses of 0.2-1.4 s, like someone talking and stopping to think."""
    rng = np.random.default_rng(seed)
    out = np.zeros(int(seconds * RATE))
    at = int(0.3 * RATE)
    while at < len(out):
        burst = int(rng.uniform(0.4, 1.6) * RATE)
        envelope = np.hanning(burst) ** 0.3
        piece = rng.standard_normal(burst) * envelope * 0.25
        out[at:at + burst] = piece[: len(out) - at]
        at += burst + int(rng.uniform(0.2, 1.4) * RATE)
    return out


def write_wav(path: str, samples: np.ndarray) -> str:
    pcm = (np.clip(samples, -1, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm.tobytes())
    return path


def make(folder: str, seconds: float = 12.0, delay: float = 1.5) -> dict:
    os.makedirs(folder, exist_ok=True)
    voice = speech_like(seconds)
    rng = np.random.default_rng(11)
    # The screen recorder starts `delay` seconds earlier and runs to the end of the session.
    late = np.concatenate([rng.standard_normal(int(delay * RATE)) * 0.003, voice])
    late = late + rng.standard_normal(len(late)) * 0.01
    cam_wav, scr_wav = write_wav(os.path.join(folder, "camera.wav"), voice), write_wav(os.path.join(folder, "screen.wav"), late)
    camera, screen = os.path.join(folder, "camera.mp4"), os.path.join(folder, "screen.mp4")
    common = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-shortest"]
    ffmpeg.run(["-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=size=1280x720:rate=30:duration={seconds}", "-i", cam_wav, *common, camera])
    ffmpeg.run(["-v", "error", "-y", "-f", "lavfi", "-i", f"smptehdbars=size=1280x720:rate=30:duration={seconds + delay}", "-i", scr_wav, *common, screen])
    os.remove(cam_wav)
    os.remove(scr_wav)
    srt = os.path.join(folder, "lesson.srt")
    with open(srt, "w", encoding="utf-8") as fh:
        fh.write(DEMO_SRT)
    return {"camera": camera, "screen": screen, "srt": srt, "expectedOffset": delay, "seconds": seconds}


def run(folder: str, prefer: str = "auto") -> dict:
    media = make(folder)
    report = {"media": media}
    report["sync"] = sync.offset(media["camera"], media["screen"], window=4.0)
    report["silence"] = silence.remove(media["camera"], os.path.join(folder, "1_paused_removed.mp4"), prefer=prefer)
    report["vertical"] = vertical.make(report["silence"]["video"], os.path.join(folder, "2_vertical.mp4"), mode="blur", prefer=prefer)
    words = captions.split_words(captions.read_srt(media["srt"]))
    words = captions.retime(words, report["silence"]["keptSourceSpans"])  # follow the pause cuts
    chunks = captions.chunks(words, keys=["confusion"])
    ass = captions.write_ass(chunks, os.path.join(folder, "captions.ass"), font="Arial", key_color="#A855F7")
    report["captions"] = {"chunks": len(chunks), "ass": ass,
                          **captions.burn(report["vertical"]["video"], ass, os.path.join(folder, "3_captioned.mp4"), prefer=prefer)}
    report["qc"] = qc.check(report["captions"]["video"], size=(1080, 1920), fps=30, sheet=os.path.join(folder, "contact_sheet.jpg"))
    with open(os.path.join(folder, "demo_report.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=1, ensure_ascii=False)
    return report
