"""Free worker guardrails: never use full or paid providers implicitly."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, PropertyMock
from fastapi.testclient import TestClient
from webapp.runtime import Runtime
from webapp.server import create_app
from lite_render import split_script

TOKEN = "local-test-token-for-unit-tests"
AUTH = {"Authorization": "Bearer " + TOKEN}


class LiteTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        work = root / "jobs"
        work.mkdir()
        self.runtime = Runtime(
            root,
            work,
            root / "lum",
            root / "chrome",
            root / "python",
            TOKEN,
            (),
            1,
            0,
            5000,
            "lite",
        )
        self.client = TestClient(create_app(self.runtime))
        self.ready = patch.object(
            Runtime, "ready", new_callable=PropertyMock, return_value=True
        )
        self.ready.start()

    def tearDown(self):
        self.ready.stop()
        self.client.close()
        self.temp.cleanup()

    def submit(self, **changes):
        conf = dict(
            title="Lite",
            voice_provider="piper",
            resolution="720p",
            fps=24,
            duration=15,
            style="022",
        )
        conf.update(changes)
        return self.client.post(
            "/api/jobs",
            headers=AUTH,
            data={"settings": json.dumps(conf), "script": "Đêm ở làng nhỏ yên tĩnh."},
        )

    def test_capability(self):
        c = self.client.get("/api/config", headers=AUTH).json()
        self.assertEqual(c["profile"], "lite")
        self.assertEqual(c["fps"], [24])
        self.assertEqual(c["max_seconds"], 30)
        self.assertTrue(c["providers"]["piper"])
        self.assertFalse(c["providers"]["voice_studio"])
        self.assertFalse(c["providers"]["elevenlabs"])
        self.assertEqual(self.client.get("/api/config").status_code, 401)
        self.assertEqual(
            self.client.get("/api/catalog", headers=AUTH).json()["local_count"], 5
        )

    def test_limits(self):
        for changes in (
            dict(voice_provider="vieneu"),
            dict(fps=30),
            dict(resolution="1080p"),
            dict(style="129"),
            dict(duration=31),
            dict(quality="delivery"),
        ):
            self.assertEqual(self.submit(**changes).status_code, 422)
        self.assertEqual(self.submit().status_code, 202)
        self.assertEqual(self.submit().status_code, 429)

    def test_storyboard_private_and_preview(self):
        path = "/api/storyboard"
        payload = {
            "script": "Nam nghe tiếng gõ cửa. Mẹ đang ngủ. Từ dưới gầm giường có tiếng nói.",
            "style": "025",
            "ratio": "9:16",
        }
        self.assertEqual(self.client.post(path, json=payload).status_code, 401)
        r = self.client.post(path, json=payload, headers=AUTH)
        self.assertEqual(r.status_code, 200, r.text[:500])
        self.assertEqual(
            [s["location"] for s in r.json()["shots"]], ["door", "bedroom", "underbed"]
        )
        self.assertTrue(
            r.json()["shots"][0]["image"].startswith("data:image/jpeg;base64,")
        )
        self.assertEqual(
            self.client.post(
                path, json={**payload, "script": "từ " * 91}, headers=AUTH
            ).status_code,
            422,
        )
        self.assertEqual(
            self.client.post(
                path, json={**payload, "style": "145"}, headers=AUTH
            ).status_code,
            422,
        )

    def test_real_director_storyboard_options(self):
        payload = {
            "script": "Một đêm Nam nghe tiếng gõ cửa. Mẹ đang ngủ. Từ dưới gầm giường có tiếng nói.",
            "style": "025",
            "ratio": "9:16",
            "effects": {
                "grade": "noir",
                "saturation": 0,
                "fog": 0,
                "grain": 0,
                "transition": "fade",
                "transition_ms": 500,
                "caption_color": "gold",
            },
        }
        r = self.client.post("/api/storyboard", json=payload, headers=AUTH)
        self.assertEqual(r.status_code, 200, r.text[:300])
        result = r.json()
        self.assertEqual(result["effects"]["grade"], "noir")
        self.assertNotEqual(
            result["comparison"]["before"], result["comparison"]["after"]
        )
        self.assertEqual(len(result["transitions"]), 3)
        self.assertNotEqual(result["transitions"][0], result["transitions"][1])
        bad = self.client.post(
            "/api/storyboard", json={**payload, "effects": {"fog": 101}}, headers=AUTH
        )
        self.assertEqual(bad.status_code, 422)

    def test_silent_provider(self):
        self.assertTrue(
            self.client.get("/api/config", headers=AUTH).json()["providers"]["silent"]
        )
        self.assertEqual(
            self.submit(
                voice_provider="silent", music="none", sound_effects=False
            ).status_code,
            202,
        )

    def test_parse(self):
        self.assertEqual(
            split_script("[0:00 – 0:05] TITLE\nĐêm yên tĩnh.\nSFX: không đọc."),
            ["Đêm yên tĩnh."],
        )
        with self.assertRaises(ValueError):
            split_script("từ " * 91)


if __name__ == "__main__":
    unittest.main()
