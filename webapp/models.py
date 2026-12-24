"""Strict public job settings. No shell arguments or user-defined paths."""

from typing import Literal
from pydantic import BaseModel, Field, ConfigDict, model_validator
from studio_options import PROFILES, dimensions
from voice_providers import MODELS
from director_effects import DirectorEffects
import re


class JobSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=100)
    duration: float | None = Field(default=30, ge=3, le=600)
    ratio: Literal["9:16", "16:9", "1:1", "4:3", "3:4"] = "9:16"
    resolution: Literal["720p", "1080p"] = "1080p"
    fps: Literal[24, 30] = 30
    quality: Literal["draft", "looks", "delivery"] = "draft"
    style: str = "auto"
    voice_provider: Literal[
        "vieneu", "voice_studio", "elevenlabs", "piper", "silent"
    ] = "vieneu"
    voice: str = Field(default="Xuân Vĩnh", min_length=1, max_length=80)
    voice_consent: bool = False
    eleven_voice_id: str = Field(default="", max_length=80)
    eleven_model: str = "eleven_multilingual_v2"
    external_voice_approved: bool = False
    captions: bool = True
    music: Literal["ambient", "none"] = "ambient"
    sound_effects: bool = True
    background_level: float = Field(default=0.65, ge=0, le=1)
    effects: DirectorEffects = Field(default_factory=DirectorEffects)

    @model_validator(mode="after")
    def validate_option_combinations(self):
        self.title = self.title.strip()
        if not self.title:
            raise ValueError("Tên dự án không được để trống")
        if self.style != "auto" and self.style not in PROFILES:
            raise ValueError("Mẫu này chưa có local animation adapter")
        if self.voice_provider == "voice_studio" and not self.voice_consent:
            raise ValueError("Cần xác nhận quyền sử dụng giọng mẫu")
        if self.voice_provider == "elevenlabs":
            if not self.external_voice_approved:
                raise ValueError(
                    "Cần đồng ý gửi lời đọc và sử dụng credits ElevenLabs cho job này"
                )
            if self.eleven_model not in MODELS or not re.fullmatch(
                r"[A-Za-z0-9_-]{3,80}", self.eleven_voice_id
            ):
                raise ValueError("Voice ID hoặc model ElevenLabs không hợp lệ")
        dimensions(self.ratio, self.resolution)
        return self

    def public(self):
        # No input script, reference path, credential or raw consent source is returned.
        data = self.model_dump()
        data.pop("eleven_voice_id", None)
        return data
