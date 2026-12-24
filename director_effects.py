"""Shared, bounded visual controls for the Lite renderer and storyboard.

All sliders operate on the exported pixels; no external services or generated audio.
"""

from functools import lru_cache
from typing import Literal
import math
import random

from pydantic import BaseModel, ConfigDict, Field
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont


class DirectorEffects(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    art: Literal["painted", "vector"] = "painted"
    grade: Literal["original", "cinema", "noir", "ember", "moonlight", "analog"] = (
        "cinema"
    )
    exposure: int = Field(default=0, ge=-40, le=40)
    contrast: int = Field(default=22, ge=-30, le=60)
    saturation: int = Field(default=85, ge=0, le=150)
    fog: int = Field(default=23, ge=0, le=100)
    grain: int = Field(default=16, ge=0, le=100)
    vignette: int = Field(default=27, ge=0, le=100)
    camera: int = Field(default=55, ge=0, le=100)
    weather: Literal["none", "dust", "rain"] = "dust"
    transition: Literal["cut", "dissolve", "fade"] = "dissolve"
    transition_ms: int = Field(default=280, ge=0, le=700)
    caption_style: Literal["outline", "box", "minimal"] = "outline"
    caption_size: Literal["small", "normal", "large"] = "normal"
    caption_color: Literal["ivory", "white", "gold", "rose"] = "ivory"
    caption_position: Literal["lower", "bottom", "upper"] = "lower"


DEFAULT = DirectorEffects()
NEUTRAL = DirectorEffects(
    grade="original",
    contrast=0,
    saturation=100,
    fog=0,
    grain=0,
    vignette=0,
    weather="none",
    transition="cut",
    transition_ms=0,
)

_TEMPS = {
    "original": (1.0, 1.0, 1.0),
    "cinema": (1.02, 1.0, 0.96),
    "noir": (1.0, 1.0, 1.0),
    "ember": (1.16, 0.95, 0.79),
    "moonlight": (0.83, 1.02, 1.14),
    "analog": (1.05, 0.98, 0.88),
}


@lru_cache(maxsize=32)
def _lut(grade, exposure, contrast):
    mult = _TEMPS[grade]
    bright = 2 ** (exposure / 70)
    c = 1 + contrast / 100
    return tuple(
        max(0, min(255, round(((v - 112) * c + 112) * bright * scale)))
        for scale in mult
        for v in range(256)
    )


@lru_cache(maxsize=4)
def _vignette(w, h):
    mask = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(mask)
    d.ellipse((-int(w * 0.16), -int(h * 0.14), int(w * 1.16), int(h * 1.14)), fill=255)
    return mask.filter(ImageFilter.GaussianBlur(max(8, min(w, h) // 4)))


@lru_cache(maxsize=5)
def _mist(w, h):
    # Several large overlapping wisps, intentionally smooth and cached.
    mask = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(mask)
    rng = random.Random(734)
    for i in range(11):
        y = int(h * (0.55 + i * 0.035))
        x = rng.randint(-w // 3, w // 2)
        d.ellipse(
            (
                x,
                y,
                x + int(w * rng.uniform(0.8, 1.6)),
                y + int(h * rng.uniform(0.04, 0.10)),
            ),
            fill=rng.randint(80, 165),
        )
    return mask.filter(ImageFilter.GaussianBlur(max(6, min(w, h) // 16)))


@lru_cache(maxsize=8)
def _noise(w, h, amount, index):
    rng = random.Random(391 + index * 113)
    raw = Image.frombytes("L", (w, h), rng.randbytes(w * h))
    scale = amount * 0.22
    return raw.point(
        [round(128 + (x - 128) * scale / 128) for x in range(256)]
    ).convert("RGB")


def apply_effects(im, effects, t, night=True):
    w, h = im.size
    if effects.grade == "noir":
        im = ImageEnhance.Color(im).enhance(effects.saturation / 100 * 0.25)
    elif effects.saturation != 100:
        im = ImageEnhance.Color(im).enhance(effects.saturation / 100)
    if effects.grade != "original" or effects.exposure or effects.contrast:
        im = im.point(_lut(effects.grade, effects.exposure, effects.contrast))
    if effects.fog:
        f = _mist(w, h)
        f = ImageChops.offset(f, int(math.sin(t * 0.5) * w * 0.14), 0).point(
            [round(x * effects.fog / 100 * 0.68) for x in range(256)]
        )
        im = Image.composite(
            Image.new("RGB", (w, h), (125, 152, 157) if night else (215, 206, 185)),
            im,
            f,
        )
    if effects.weather != "none":
        d = ImageDraw.Draw(im, "RGBA")
        rng = random.Random(913)
        count = 45 if effects.weather == "rain" else 23
        for i in range(count):
            x = (rng.uniform(0, w) + t * (12 + i % 5)) % w
            y = (
                rng.uniform(0, h)
                + t * ((h * 0.65) if effects.weather == "rain" else 4 + i % 4)
            ) % h
            if effects.weather == "rain":
                d.line(
                    (x, y, x - w * 0.017, y + h * 0.037),
                    fill=(177, 204, 216, 60 + (i % 3) * 15),
                    width=max(1, w // 400),
                )
            else:
                r = max(0.6, w * (0.0012 + (i % 3) * 0.0005))
                d.ellipse(
                    (x - r, y - r, x + r, y + r),
                    fill=(222, 209, 167, 31 + (i % 3) * 12),
                )
    if effects.vignette:
        mask = _vignette(w, h).point(
            [255 - round((255 - x) * effects.vignette / 100 * 0.87) for x in range(256)]
        )
        im = Image.composite(im, Image.new("RGB", (w, h), (7, 8, 13)), mask)
    if effects.grain:
        im = ImageChops.add(
            im, _noise(w, h, effects.grain, int(t * 12) % 5), scale=1.0, offset=-128
        )
    if effects.grade == "analog":
        d = ImageDraw.Draw(im, "RGBA")
        for y in range(int(t * 5) % 4, h, 5):
            d.line((0, y, w, y), fill=(8, 8, 12, 21), width=1)
    return im


def camera_frame(im, framing, location, subject, progress, effects):
    w, h = im.size
    u = max(0, min(1, progress))
    ease = u * u * (3 - 2 * u)
    intensity = effects.camera / 55
    if framing == "extreme":
        z = 1.42 + 0.14 * ease * intensity
        focus = 0.50 if location == "underbed" else 0.40
        yf = 0.85 if location == "underbed" else 0.33
    elif framing in ("close", "low"):
        z = 1.08 + 0.12 * ease * intensity
        focus = (
            0.56
            if location in ("door", "underbed") and subject in ("door", "shadow")
            else 0.42
        )
        yf = 0.65 if framing == "low" else 0.4
    else:
        z = 1 + 0.065 * ease * intensity
        focus = 0.50
        yf = 0.45
    # Even at camera=0 an authored close shot keeps its intentional framing;
    # the slider controls moving dolly, not semantic shot selection.
    dw = w / z
    dh = h / z
    left = (w - dw) * focus
    top = (h - dh) * yf
    return im.crop(
        (
            int(left),
            int(top),
            max(int(left) + 1, int(left + dw)),
            max(int(top) + 1, int(top + dh)),
        )
    ).resize((w, h), Image.Resampling.BICUBIC)


def transition_frame(previous, current, elapsed, shot_duration, effects):
    duration = min(effects.transition_ms / 1000, shot_duration * 0.35)
    if (
        previous is None
        or effects.transition == "cut"
        or duration <= 0
        or elapsed >= duration
    ):
        return current
    u = max(0, min(1, elapsed / duration))
    u = u * u * (3 - 2 * u)
    if effects.transition == "fade":
        black = Image.new("RGB", current.size, (8, 8, 13))
        return (
            Image.blend(previous, black, u * 2)
            if u < 0.5
            else Image.blend(black, current, (u - 0.5) * 2)
        )
    return Image.blend(previous, current, u)


@lru_cache(maxsize=12)
def _font(edge, size):
    divisor = {"small": 25, "normal": 21, "large": 18}[size]
    return ImageFont.truetype(
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", max(12, edge // divisor)
    )


def draw_caption(im, text, effects):
    if not text:
        return im
    w, h = im.size
    f = _font(min(w, h), effects.caption_size)
    lines = []
    line = ""
    for word in text.split():
        candidate = (line + " " + word).strip()
        if line and f.getlength(candidate) > w * 0.87:
            lines.append(line)
            line = word
        else:
            line = candidate
    if line:
        lines.append(line)
    step = f.size * 1.18
    pos = {
        "upper": 0.12,
        "lower": 0.87 - step * len(lines) / h,
        "bottom": 0.94 - step * len(lines) / h,
    }[effects.caption_position]
    y = h * pos
    d = ImageDraw.Draw(im, "RGBA")
    color = {
        "ivory": "#fff4da",
        "white": "#ffffff",
        "gold": "#ffcf72",
        "rose": "#ffd4e5",
    }[effects.caption_color]
    if effects.caption_style == "box":
        width = min(w * 0.94, max(f.getlength(v) for v in lines) + f.size * 1.1)
        d.rounded_rectangle(
            (
                w * 0.5 - width * 0.5,
                y - f.size * 0.24,
                w * 0.5 + width * 0.5,
                y + step * len(lines) + f.size * 0.15,
            ),
            radius=max(3, f.size // 3),
            fill=(13, 12, 20, 210),
        )
    stroke = (
        max(1, min(w, h) // 160)
        if effects.caption_style == "outline"
        else (1 if effects.caption_style == "minimal" else 0)
    )
    for line in lines:
        d.text(
            (w * 0.5, y),
            line,
            font=f,
            fill=color,
            anchor="mt",
            stroke_width=stroke,
            stroke_fill="#17141a",
        )
        y += step
    return im
