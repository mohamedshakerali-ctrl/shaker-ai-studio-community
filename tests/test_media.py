"""End-to-end checks on generated media. Needs FFmpeg with libx264 and libass; NVENC is optional."""
import json
import os
import subprocess
import sys
import unittest

import numpy as np

import helpers
from helpers import MediaCase, needs_ffmpeg
from shaker_studio import captions, encode, ffmpeg, qc, silence, sync, vertical


@needs_ffmpeg
class Sync(MediaCase):
    def test_offset_is_found(self):
        r = sync.offset(self.media["camera"], self.media["screen"], window=4.0)
        self.assertAlmostEqual(r["offset"], self.delay, delta=0.01)
        self.assertTrue(r["confident"], r)


@needs_ffmpeg
class Silence(MediaCase):
    def test_detect_finds_the_pauses(self):
        spans = silence.detect(self.media["camera"])
        self.assertGreaterEqual(len(spans), 3)
        self.assertTrue(all(e > s for s, e in spans))

    def test_remove_shortens_and_keeps_sync_and_level(self):
        out = self.path("cut.mp4")
        r = silence.remove(self.media["camera"], out, prefer="x264")
        info = ffmpeg.probe(out)
        self.assertGreater(r["removedSeconds"], 1.0)
        self.assertAlmostEqual(info["seconds"], r["outputSeconds"], delta=0.1)
        self.assertLessEqual(r["peakAfter"], -0.9)
        self.assertTrue(os.path.isfile(r["report"]))
        with open(r["report"], encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["keptSourceSpans"], r["keptSourceSpans"])

    def test_keep_frames(self):
        self.assertEqual(silence.keep_frames([(1.0, 2.0)], 3.0, 0.1, 10), [(0, 11), (19, 30)])
        self.assertEqual(silence.keep_frames([(1.0, 1.1)], 3.0, 0.1, 10), [(0, 30)])  # too short to cut


@needs_ffmpeg
class Vertical(MediaCase):
    def test_blur_and_crop_are_9_by_16_without_borders(self):
        for mode in ("blur", "crop"):
            out = self.path(f"v_{mode}.mp4")
            r = vertical.make(self.media["camera"], out, mode=mode, seconds=3, prefer="x264")
            self.assertEqual((r["width"], r["height"]), (1080, 1920))
            self.assertEqual(qc.borders(out, 3.0), [], mode)

    def test_filter_validation(self):
        with self.assertRaises(ValueError):
            vertical.build_filter(1920, 1080, "stretch", 0.5, 1080, 1920, "none", 30)


@needs_ffmpeg
class Captions(MediaCase):
    def test_burn_draws_text(self):
        src = self.path("short.mp4")
        vertical.make(self.media["camera"], src, mode="crop", seconds=3, prefer="x264")
        ass = captions.write_ass([{"start": 0.0, "end": 3.0, "text": "Hello يا جماعة", "key": ["Hello"]}], self.path("t.ass"))
        out = self.path("burned.mp4")
        captions.burn(src, ass, out, prefer="x264")
        a = ffmpeg.frame(src, 1.0, 270, 480).astype(int)
        b = ffmpeg.frame(out, 1.0, 270, 480).astype(int)
        changed = np.abs(a - b).max(axis=2) > 60
        rows = np.where(changed.any(axis=1))[0]
        self.assertGreater(changed.sum(), 200, "no caption pixels found")
        self.assertGreater(rows.min(), 240, "caption should sit in the lower half")


@needs_ffmpeg
class Export(MediaCase):
    def test_x264_export_keeps_every_frame(self):
        r = encode.export(self.media["camera"], self.path("export.mp4"), prefer="x264")
        self.assertEqual(r["framesIn"], r["framesOut"])
        self.assertTrue(r["decodeOk"])
        with self.assertRaises(FileExistsError):
            encode.export(self.media["camera"], self.path("export.mp4"), prefer="x264")

    def test_auto_always_gives_a_working_encoder(self):
        choice = encode.pick("auto")
        self.assertIn(choice["name"], ("h264_nvenc", "libx264"))

    @unittest.skipUnless(os.environ.get("SHAKER_TEST_NVENC") == "1", "set SHAKER_TEST_NVENC=1 on a machine with an NVIDIA GPU")
    def test_nvenc_export(self):
        r = encode.export(self.media["camera"], self.path("export_nvenc.mp4"), prefer="nvenc")
        self.assertEqual(r["encoder"], "h264_nvenc")
        self.assertEqual(r["framesIn"], r["framesOut"])


@needs_ffmpeg
class QualityCheck(MediaCase):
    def test_good_video_passes(self):
        out = self.path("good.mp4")
        vertical.make(self.media["camera"], out, mode="blur", seconds=4, prefer="x264")
        r = qc.check(out, size=(1080, 1920), fps=30, sheet=self.path("sheet.jpg"))
        self.assertTrue(r["ok"], r["problems"])
        self.assertTrue(os.path.isfile(r["contactSheet"]))

    def test_letterbox_and_loud_peak_are_flagged(self):
        bad = self.path("bad.mp4")
        ffmpeg.run(["-v", "error", "-y", "-t", "4", "-i", self.media["camera"], "-vf", "scale=1080:608,pad=1080:1920:0:656",
                    "-af", "volume=12dB", "-c:v", "libx264", "-preset", "veryfast", "-c:a", "aac", bad])
        r = qc.check(bad, size=(1080, 1920))
        self.assertFalse(r["ok"])
        text = " ".join(r["problems"])
        self.assertIn("black border", text)
        self.assertIn("true peak", text)

    def test_wrong_size_is_flagged(self):
        r = qc.check(self.media["camera"], size=(1080, 1920))
        self.assertIn("size is 1280x720", " ".join(r["problems"]))


@needs_ffmpeg
class CommandLine(unittest.TestCase):
    def run_cli(self, *args):
        env = dict(os.environ, PYTHONPATH=os.path.join(helpers.ROOT, "src"))
        return subprocess.run([sys.executable, "-X", "utf8", "-m", "shaker_studio", *args], capture_output=True, text=True,
                              encoding="utf-8", env=env)

    def test_doctor(self):
        p = self.run_cli("doctor")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertTrue(json.loads(p.stdout)["libass"])

    def test_missing_file_gives_json_error(self):
        p = self.run_cli("export", "no-such-file.mp4", "out.mp4")
        self.assertEqual(p.returncode, 1)
        self.assertFalse(json.loads(p.stdout)["ok"])


if __name__ == "__main__":
    unittest.main()
