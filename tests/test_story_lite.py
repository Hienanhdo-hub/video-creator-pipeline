import base64
import io
import unittest
from PIL import Image, ImageChops
from story_lite import split_script, spoken_text, plan_shots, render_frame
from lite_render import active_caption, visual_cues


class StoryLiteTest(unittest.TestCase):
    def test_spoken_markup_and_limit(self):
        raw = (
            "[0:00 – 0:05] ĐÊM\n# Heading\nSFX: "
            + ("không đọc " * 99)
            + "\n<CHAR>Ai đó?</CHAR>\n[Quay lại giọng kể] Nam lắng nghe."
        )
        self.assertEqual(spoken_text(raw), "Ai đó? Nam lắng nghe.")
        self.assertEqual(split_script(raw), ["Ai đó?", "Nam lắng nghe."])
        with self.assertRaises(ValueError):
            split_script("từ " * 91)

    def test_narrative_continuity(self):
        text = "Làng nhỏ chìm vào đêm. Nam nghe tiếng mẹ gọi ngoài cửa. Cậu thấy mẹ vẫn đang ngủ. Rồi từ dưới gầm giường, giọng nói ấy lại vang lên: Con không mở cửa cho mẹ sao?"
        shots = plan_shots(split_script(text))
        self.assertIn("village", [s.location for s in shots])
        self.assertIn("door", [s.location for s in shots])
        self.assertIn("bedroom", [s.location for s in shots])
        self.assertEqual(shots[-1].location, "underbed")
        self.assertEqual(shots[-1].action, "reveal")
        self.assertIn("mother", [s.subject for s in shots])

    def test_different_script_has_different_story(self):
        shots = plan_shots(
            split_script(
                "Sáng sớm, Lan đi vào rừng hái thuốc. Bên bờ suối Lan nhìn thấy một con nai. Lan cầm bó lá thuốc trên đường mòn."
            )
        )
        self.assertIn("forest", [s.location for s in shots])
        self.assertIn("river", [s.location for s in shots])
        self.assertTrue(all(s.lighting == "day" for s in shots))
        self.assertNotIn("underbed", [s.location for s in shots])
        frames = [render_frame(180, 320, s, "025", 0.5, 0.5) for s in shots]
        self.assertGreater(len(set(im.tobytes() for im in frames)), 1)

    def test_picture_motion_and_caption_bounds(self):
        shot = plan_shots(["Nam bước đi vào rừng."])[0]
        im = render_frame(160, 280, shot, "004", 0, 0)
        next_im = render_frame(160, 280, shot, "004", 0.75, 0.75)
        self.assertIsNotNone(ImageChops.difference(im, next_im).getbbox())
        cues = visual_cues(["Một câu.", "Một câu khác."], 12)
        self.assertTrue(active_caption(cues[0], 0))
        self.assertFalse(active_caption(cues[0], cues[0]["end"]))
        self.assertFalse(active_caption(cues[-1], 12))


if __name__ == "__main__":
    unittest.main()
