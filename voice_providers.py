"""Server-only optional ElevenLabs adapter. No external request without explicit opt-in."""

import json
import os
import re
import urllib.request
import urllib.error
from pathlib import Path

MODELS = {"eleven_multilingual_v2", "eleven_v3", "eleven_flash_v2_5", "eleven_turbo_v2_5"}
_ID = re.compile(r"^[A-Za-z0-9_-]{3,80}$")


def validate_elevenlabs(voice_id, model, allow_external):
    if not allow_external or os.getenv("STUDIO_ENABLE_ELEVENLABS") != "1":
        raise ValueError(
            "ElevenLabs requires server enablement and explicit per-job cost/data approval."
        )
    if not os.getenv("ELEVENLABS_API_KEY"):
        raise ValueError("ElevenLabs server key is not configured.")
    if not _ID.fullmatch(voice_id or "") or model not in MODELS:
        raise ValueError("Invalid ElevenLabs voice id or model.")


class ElevenLabsVoice:
    def __init__(self, voice_id, model, allow_external, opener=None):
        validate_elevenlabs(voice_id, model, allow_external)
        self.voice_id = voice_id
        self.model = model
        self._api_key = os.environ["ELEVENLABS_API_KEY"]
        self.opener = opener or urllib.request.urlopen

    def synthesize(self, text, destination):
        # Output contained in a temporary private job folder, never browser/GitHub.
        if not text.strip():
            raise ValueError("Empty speech text")
        url = f"https://api.elevenlabs.io/v1/text-to-speech/{self.voice_id}?output_format=mp3_44100_128"
        body = {
            "text": text,
            "model_id": self.model,
            "voice_settings": {"stability": 0.55, "similarity_boost": 0.75},
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode(),
            method="POST",
            headers={
                "xi-api-key": self._api_key,
                "Content-Type": "application/json",
                "Accept": "audio/mpeg",
            },
        )
        try:
            with self.opener(req, timeout=120) as response:
                content = response.read(8 * 1024 * 1024 + 1)
        except urllib.error.HTTPError as e:
            raise RuntimeError(
                f"ElevenLabs request failed (HTTP {e.code}); check credits/voice permissions"
            ) from None
        except OSError:
            raise RuntimeError("ElevenLabs connection failed") from None
        if not content or len(content) > 8 * 1024 * 1024:
            raise RuntimeError("ElevenLabs returned invalid audio length")
        Path(destination).write_bytes(content)
