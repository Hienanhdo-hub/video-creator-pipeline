"""Unit/API tests: no render or paid service/network calls."""

import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from pydantic import ValidationError
from studio_options import dimensions, choose_style, PROFILES
from voice_providers import ElevenLabsVoice
from webapp.models import JobSettings
from webapp.runtime import Runtime
from webapp.server import create_app
from webapp.manager import JobManager

TOKEN = "unit-test-token-only-not-a-real-secret"
ORIGIN = "https://studio.example.test"
AUTH = {"Authorization": "Bearer " + TOKEN}


class SettingsTests(unittest.TestCase):
    def test_formats(self):
        self.assertEqual(dimensions("9:16", "1080p"), (1080, 1920))
        self.assertEqual(dimensions("16:9", "720p"), (1280, 720))
        self.assertEqual(dimensions("1:1", "1080p"), (1080, 1080))
        self.assertEqual(dimensions("4:3", "720p"), (960, 720))
        self.assertEqual(dimensions("3:4", "720p"), (720, 960))
        self.assertEqual(choose_style("auto", "truyện ma xó").id, "025")
        self.assertEqual(choose_style("022", "test").effect, "vhs")
        self.assertEqual(len(PROFILES), 15)

    def test_strict(self):
        with self.assertRaises(ValidationError):
            JobSettings(title="x", fps=60)
        with self.assertRaises(ValidationError):
            JobSettings(title="x", style="999")
        with self.assertRaises(ValidationError):
            JobSettings(title="x", voice_provider="voice_studio")
        with self.assertRaises(ValidationError):
            JobSettings(title="x", voice_provider="elevenlabs", eleven_voice_id="voice_id")
        with self.assertRaises(ValidationError):
            JobSettings(title="x", unknown="bad")
        self.assertEqual(
            JobSettings(title="x", style="022", ratio="16:9", resolution="720p", fps=24).fps, 24
        )

    def test_eleven_opt_in_and_mock(self):
        with patch.dict(
            os.environ, {"ELEVENLABS_API_KEY": "mock_only", "STUDIO_ENABLE_ELEVENLABS": "0"}
        ):
            with self.assertRaises(ValueError):
                ElevenLabsVoice("testvoice", "eleven_multilingual_v2", True)
        calls = []

        class Stub:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self, n):
                return b"mock-audio"

        def opener(req, timeout):
            calls.append(req)
            return Stub()

        with tempfile.TemporaryDirectory() as t, patch.dict(
            os.environ, {"ELEVENLABS_API_KEY": "mock_only", "STUDIO_ENABLE_ELEVENLABS": "1"}
        ):
            with self.assertRaises(ValueError):
                ElevenLabsVoice("testvoice", "eleven_multilingual_v2", False, opener)
            v = ElevenLabsVoice("testvoice", "eleven_multilingual_v2", True, opener)
            p = Path(t) / "test.mp3"
            v.synthesize("Testing", p)
            self.assertEqual(p.read_bytes(), b"mock-audio")
            self.assertEqual(len(calls), 1)
            self.assertIn("text-to-speech/testvoice", calls[0].full_url)
            self.assertEqual(json.loads(calls[0].data)["text"], "Testing")


class APITests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        lum = root / "lumreels"
        (lum / "templates").mkdir(parents=True)
        (lum / "templates" / "catalog.json").write_text(
            json.dumps(
                [
                    {"id": "025", "name": "Tranh khắc gỗ", "category": "faceless"},
                    {"id": "999", "name": "Test unsupported", "category": "faceless"},
                ]
            )
        )
        self.runtime = Runtime(
            root, root / "jobs", lum, root / "chrome", root / "python", TOKEN, (ORIGIN,), 4
        )
        self.runtime.work.mkdir()
        self.app = create_app(self.runtime)
        self.client = TestClient(self.app)  # No lifespan => no subprocesses.
        self.ready_patch = patch.object(
            Runtime,
            "ready",
            new_callable=__import__("unittest").mock.PropertyMock,
            return_value=True,
        )
        self.ready_patch.start()

    def tearDown(self):
        self.ready_patch.stop()
        self.client.close()
        self.tmp.cleanup()

    def submit(self, settings=None, text="Đêm ở làng nhỏ thật yên bình."):
        return self.client.post(
            "/api/jobs",
            headers=AUTH,
            data={"settings": json.dumps(settings or {"title": "Test"}), "script": text},
        )

    def test_auth_and_catalog(self):
        self.assertEqual(self.client.get("/api/jobs").status_code, 401)
        self.assertEqual(self.client.get("/api/config", headers=AUTH).status_code, 200)
        c = self.client.get("/api/catalog", headers=AUTH).json()
        self.assertEqual(c["count"], 2)
        self.assertEqual(c["local_count"], 1)
        self.assertFalse(c["styles"][1]["supported"])

    def test_job_queue_cancel_and_delete(self):
        r = self.submit(
            {"title": "A", "ratio": "16:9", "resolution": "720p", "fps": 24, "style": "022"}
        )
        self.assertEqual(r.status_code, 202, r.text)
        j = r.json()
        self.assertEqual(j["status"], "queued")
        self.assertNotIn("script", j)
        self.assertNotIn("voice_file", j)
        self.assertEqual(
            self.client.get(f"/api/jobs/{j['id']}/download/video", headers=AUTH).status_code, 409
        )
        c = self.client.post(f"/api/jobs/{j['id']}/cancel", headers=AUTH).json()
        self.assertEqual(c["status"], "cancelled")
        self.assertEqual(self.client.delete(f"/api/jobs/{j['id']}", headers=AUTH).status_code, 200)

    def test_guardrails(self):
        self.assertEqual(self.submit({"title": "x", "style": "999"}).status_code, 422)
        self.assertEqual(
            self.submit(
                {"title": "x", "voice_provider": "voice_studio", "voice_consent": False}
            ).status_code,
            422,
        )
        self.assertEqual(
            self.submit(
                {"title": "x", "voice_provider": "voice_studio", "voice_consent": True}
            ).status_code,
            422,
        )
        with patch.dict(os.environ, {"STUDIO_ENABLE_ELEVENLABS": "0", "ELEVENLABS_API_KEY": ""}):
            self.assertEqual(
                self.submit(
                    {
                        "title": "x",
                        "voice_provider": "elevenlabs",
                        "eleven_voice_id": "testvoice",
                        "external_voice_approved": True,
                    }
                ).status_code,
                503,
            )
        self.assertEqual(self.submit(text="").status_code, 422)

    def test_cors_exact(self):
        h = {
            "Origin": ORIGIN,
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization",
            "Access-Control-Request-Private-Network": "true",
        }
        r = self.client.options("/api/config", headers=h)
        self.assertEqual(r.headers.get("access-control-allow-origin"), ORIGIN)
        self.assertEqual(r.headers.get("access-control-allow-private-network"), "true")
        h["Origin"] = "https://untrusted.test"
        r = self.client.options("/api/config", headers=h)
        self.assertIsNone(r.headers.get("access-control-allow-origin"))

    def test_authenticated_download(self):
        j = self.submit().json()["id"]
        p = self.runtime.work / j / "output.mp4"
        p.write_bytes(b"sample-video")
        self.app.state.manager._set(
            j, status="complete", qa={"width": 1080, "height": 1920, "fps": 30}
        )
        r = self.client.get(f"/api/jobs/{j}/download/video", headers=AUTH)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.content, b"sample-video")
        self.assertIn("attachment", r.headers["content-disposition"])
        self.assertEqual(self.client.get(f"/api/jobs/{j}/download/video").status_code, 401)


if __name__ == "__main__":
    unittest.main()
