"""Optional: transcription with a local whisper.cpp build. Skipped unless these are set:
SHAKER_WHISPER_CLI, SHAKER_WHISPER_MODEL, SHAKER_TEST_SPEECH (a speech recording) and
SHAKER_TEST_SPEECH_WORDS (comma-separated words that must appear in the transcript)."""
import os
import shutil
import tempfile
import unittest

import helpers  # noqa: F401
from helpers import needs_ffmpeg
from shaker_studio import captions, transcribe

NEEDED = ("SHAKER_WHISPER_CLI", "SHAKER_WHISPER_MODEL", "SHAKER_TEST_SPEECH", "SHAKER_TEST_SPEECH_WORDS")


@needs_ffmpeg
@unittest.skipUnless(all(os.environ.get(k) for k in NEEDED), "whisper.cpp test needs " + ", ".join(NEEDED))
class Transcribe(unittest.TestCase):
    def test_word_level_transcript(self):
        tmp = tempfile.mkdtemp(prefix="shaker-whisper-")
        try:
            r = transcribe.transcribe(os.environ["SHAKER_TEST_SPEECH"], os.path.join(tmp, "speech"), language="en", words=True)
            words = captions.read_srt(r["srt"])
            text = " ".join(x["text"] for x in words).lower()
            for expected in os.environ["SHAKER_TEST_SPEECH_WORDS"].lower().split(","):
                self.assertIn(expected.strip(), text)
            self.assertGreater(len(words), 5)
            self.assertTrue(all(b["start"] >= a["start"] for a, b in zip(words, words[1:])))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
