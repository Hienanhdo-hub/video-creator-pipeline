import unittest
from PIL import Image, ImageChops
from pydantic import ValidationError
from story_lite import plan_shots, render_frame
from director_effects import (
    DirectorEffects,
    NEUTRAL,
    apply_effects,
    transition_frame,
    draw_caption,
)
from painted_story import ASSETS, sprite, has_paint
from webapp.models import JobSettings


class DirectorTests(unittest.TestCase):
    def test_bounded_options(self):
        for kw in (
            {"grain": 101},
            {"camera": -1},
            {"transition_ms": 701},
            {"grade": "bad"},
            {"random": "unsupported"},
        ):
            with self.assertRaises(ValidationError):
                DirectorEffects(**kw)
        job = JobSettings(title="Demo", effects={"fog": 78, "caption_color": "rose"})
        self.assertEqual(job.effects.fog, 78)
        self.assertEqual(job.public()["effects"]["caption_color"], "rose")

    def test_painted_assets_and_fallback(self):
        self.assertEqual(len(list(ASSETS.glob("*.webp"))), 16)
        self.assertEqual(sprite("portrait").mode, "RGBA")
        self.assertEqual(sprite("creature").getchannel("A").getextrema(), (0, 255))
        shot = plan_shots(["Một đêm Nam nghe tiếng gọi ngoài cửa."])[0]
        self.assertTrue(has_paint(shot))
        p = render_frame(180, 320, shot, "025", 1, 0.5, NEUTRAL)
        v = render_frame(
            180, 320, shot, "025", 1, 0.5, NEUTRAL.model_copy(update={"art": "vector"})
        )
        self.assertIsNotNone(ImageChops.difference(p, v).getbbox())
        day = plan_shots(["Sáng sớm Lan đi vào rừng."])[0]
        self.assertFalse(has_paint(day))

    def test_effects_change_pixels(self):
        shot = plan_shots(["Một đêm Nam nghe tiếng gọi ngoài cửa."])[0]
        original = render_frame(180, 320, shot, "025", 1, 0.6, NEUTRAL)
        for kw in (
            {"grade": "noir", "saturation": 0},
            {"exposure": 30},
            {"contrast": 40},
            {"saturation": 10},
            {"fog": 80},
            {"grain": 75},
            {"vignette": 90},
            {"weather": "rain"},
            {"camera": 100},
        ):
            updated = render_frame(
                180, 320, shot, "025", 1, 0.6, NEUTRAL.model_copy(update=kw)
            )
            self.assertIsNotNone(
                ImageChops.difference(original, updated).getbbox(), str(kw)
            )

    def test_transitions_and_subtitles(self):
        a = Image.new("RGB", (100, 100), (255, 0, 0))
        b = Image.new("RGB", (100, 100), (0, 0, 255))
        effect = DirectorEffects(transition="dissolve", transition_ms=400)
        self.assertEqual(
            transition_frame(a, b, 0.2, 4, effect).getpixel((0, 0)), (127, 0, 127)
        )
        self.assertEqual(
            transition_frame(a, b, 0.6, 4, effect).getpixel((0, 0)), (0, 0, 255)
        )
        fade = DirectorEffects(transition="fade", transition_ms=400)
        self.assertEqual(
            transition_frame(a, b, 0.2, 4, fade).getpixel((0, 0)), (8, 8, 13)
        )
        image = Image.new("RGB", (240, 400), (36, 38, 45))
        p = image.copy()
        q = image.copy()
        draw_caption(p, "Chỉ một câu.", DirectorEffects())
        draw_caption(
            q,
            "Chỉ một câu.",
            DirectorEffects(
                caption_style="box", caption_color="gold", caption_position="upper"
            ),
        )
        self.assertIsNotNone(ImageChops.difference(p, q).getbbox())


if __name__ == "__main__":
    unittest.main()
