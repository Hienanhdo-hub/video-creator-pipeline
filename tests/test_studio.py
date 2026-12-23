import unittest
from studio import parse, utterances, plan, ts


class Tests(unittest.TestCase):
    def test_script_timecode_and_sfx(self):
        b = parse(
            "[0:00 – 0:10] Test\n(SFX: do not speak)\nChào bạn. <CHAR> Một... hai... ba... </CHAR> Ở đây."
        )
        self.assertEqual(b[0]["target"], 10)
        u = utterances(b[0])
        self.assertNotIn("SFX", " ".join(x[0] for x in u))
        self.assertTrue(any(c and "Một" in t for t, c in u))

    def test_timeline(self):
        c = [
            {"a": 0, "b": 3, "segment": 0, "text": "Chìa khóa mất đồ", "character": False},
            {"a": 3, "b": 5, "segment": 0, "text": "Bát hương góc khuất", "character": False},
            {"a": 5, "b": 7.7, "segment": 0, "text": "Một... hai... ba...", "character": True},
        ]
        r = plan(c, [{"start": 0, "end": 8, "title": "Opening"}])
        self.assertEqual(r[0]["start"], 0)
        self.assertEqual(r[-1]["end"], 8)
        self.assertTrue(any(x["kind"] == "count" for x in r))
        self.assertEqual(ts(61.25), "00:01:01,250")

    def test_plain_script(self):
        self.assertEqual(parse("Một câu tiếng Việt.")[0]["text"], ["Một câu tiếng Việt."])


if __name__ == "__main__":
    unittest.main()
