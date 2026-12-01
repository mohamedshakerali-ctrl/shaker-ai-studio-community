import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from shaker_studio import ffmpeg  # noqa: E402


def have_ffmpeg() -> bool:
    try:
        ffmpeg.find("ffmpeg")
        ffmpeg.find("ffprobe")
        return True
    except ffmpeg.ToolMissing:
        return False


needs_ffmpeg = unittest.skipUnless(have_ffmpeg(), "FFmpeg is not installed (set SHAKER_FFMPEG / SHAKER_FFPROBE or add it to PATH)")


class MediaCase(unittest.TestCase):
    """Generates the safe demo media once per test class in a temporary folder."""

    seconds = 12.0
    delay = 1.5

    @classmethod
    def setUpClass(cls):
        from shaker_studio import demo
        cls.tmp = tempfile.mkdtemp(prefix="shaker-test-")
        cls.media = demo.make(cls.tmp, cls.seconds, cls.delay)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def path(self, name):
        return os.path.join(self.tmp, name)
