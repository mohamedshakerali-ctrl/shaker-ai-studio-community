"""Caption logic: pure Python, no FFmpeg needed."""
import os
import tempfile
import unittest

import helpers  # noqa: F401  (adds src to sys.path)
from shaker_studio import captions as C


def w(start, end, text):
    return {"start": start, "end": end, "text": text}


class Timing(unittest.TestCase):
    def test_stamp_round_trip(self):
        for t in (0.0, 1.234, 61.5, 3725.042):
            self.assertAlmostEqual(C.seconds(C.stamp(t)), t, places=3)

    def test_read_srt_keeps_multiline_text(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "a.srt")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("1\n00:00:01,000 --> 00:00:02,500\nhello\nthere\n\n2\n00:00:03,000 --> 00:00:04,000\nمرحبا\n")
            items = C.read_srt(path)
        self.assertEqual([i["text"] for i in items], ["hello there", "مرحبا"])
        self.assertEqual(items[0]["start"], 1.0)
        self.assertEqual(items[0]["end"], 2.5)


class Correct(unittest.TestCase):
    def test_multiword_fix_keeps_timing_and_punctuation(self):
        words = [w(0, 0.4, "the"), w(0.4, 0.8, "con"), w(0.8, 1.2, "fusion."), w(1.3, 1.6, "ok")]
        out, used = C.correct(words, {"con fusion": "confusion", "ok": ""})
        self.assertEqual([x["text"] for x in out], ["the", "confusion."])
        self.assertEqual((out[1]["start"], out[1]["end"]), (0.4, 1.2))
        self.assertEqual(len(used), 2)


class Chunks(unittest.TestCase):
    def test_script_change_pause_and_length_split_chunks(self):
        words = [w(0.0, 0.3, "This"), w(0.3, 0.6, "is"), w(0.6, 0.9, "confusion"), w(0.9, 1.2, "يعني"), w(1.2, 1.5, "لخبطة"),
                 w(2.5, 2.8, "next"), w(2.8, 3.1, "one")]
        out = C.chunks(words, keys=["confusion"])
        self.assertEqual([c["text"] for c in out], ["This is confusion", "يعني لخبطة", "next one"])
        self.assertEqual([c["lang"] for c in out], ["en", "ar", "en"])
        self.assertEqual(out[0]["key"], ["confusion"])
        for a, b in zip(out, out[1:]):
            self.assertLessEqual(a["end"], b["start"])

    def test_max_words(self):
        words = [w(i * 0.2, i * 0.2 + 0.2, f"w{i}") for i in range(9)]
        self.assertTrue(all(len(c["text"].split()) <= 4 for c in C.chunks(words)))

    def test_split_words_shares_time_by_length(self):
        out = C.split_words([w(0.0, 2.0, "aa bbbbbb")])
        self.assertEqual([x["text"] for x in out], ["aa", "bbbbbb"])
        self.assertAlmostEqual(out[0]["end"], 0.5, places=3)
        self.assertAlmostEqual(out[1]["end"], 2.0, places=3)


class KeyWords(unittest.TestCase):
    def test_arabic_letters_spelling_of_english_word_is_found(self):
        words = [w(0, 0.5, "دي"), w(0.5, 1.2, "كونفيوجن"), w(1.2, 1.6, "يعني")]
        self.assertEqual(C.heard_keys(words, ["confusion"]), [(0.5, "confusion")])

    def test_word_split_in_two_is_found(self):
        self.assertEqual(C.heard_keys([w(0, 0.4, "كون"), w(0.4, 0.9, "فيوجن")], ["confusion"]), [(0, "confusion")])

    def test_unrelated_word_is_not_matched(self):
        self.assertEqual(C.heard_keys([w(0, 0.5, "generosity")], ["confusion"]), [])


class Retime(unittest.TestCase):
    def test_words_follow_the_cuts(self):
        spans = [[0.0, 2.0], [3.0, 5.0]]          # 2..3 s was a removed pause
        out = C.retime([w(0.5, 1.0, "a"), w(2.2, 2.8, "gone"), w(3.5, 4.0, "b"), w(1.8, 3.2, "across")], spans)
        texts = {x["text"]: (x["start"], x["end"]) for x in out}
        self.assertEqual(texts["a"], (0.5, 1.0))
        self.assertNotIn("gone", texts)
        self.assertEqual(texts["b"], (2.5, 3.0))
        self.assertEqual(texts["across"], (1.8, 2.2))


class Ass(unittest.TestCase):
    def test_colour_and_escape(self):
        self.assertEqual(C.ass_color("#A855F7"), "&H00F755A8")
        self.assertNotIn("{", C.ass_escape("a{b}c"))
        with self.assertRaises(ValueError):
            C.ass_color("purple")

    def test_written_file_colours_key_words(self):
        with tempfile.TemporaryDirectory() as d:
            path = C.write_ass([{"start": 0, "end": 1, "text": "the CONFUSION.", "key": ["CONFUSION"]}], os.path.join(d, "c.ass"),
                               key_color="#FF0000")
            with open(path, encoding="utf-8-sig") as fh:
                text = fh.read()
        self.assertIn("PlayResY: 1920", text)
        self.assertIn("{\\c&H000000FF}CONFUSION.{\\r}", text)
        self.assertIn("Dialogue: 0,0:00:00.00,0:00:01.00,Caption", text)


if __name__ == "__main__":
    unittest.main()
