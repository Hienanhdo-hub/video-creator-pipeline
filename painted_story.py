"""Original painted scene and transparent character plates, composited at runtime.

Art was generated specifically for this project's fictional stories. No external
media, copyrighted character likenesses, audio, or network fetches are required.
The painted atlas maps to supported semantic scene categories; other settings
retain the existing procedural illustrator. These are 2.5D plates, not a
text-to-video photoreal generator or native LumReels renderer.
"""

from pathlib import Path
from functools import lru_cache
import math

from PIL import Image, ImageDraw, ImageFilter, ImageOps, ImageEnhance

ASSETS = Path(__file__).resolve().parent / "assets" / "story-paint"
ENVIRONMENTS = {
    "village",
    "door",
    "bedroom",
    "underbed",
    "forest",
    "river",
    "kitchen",
    "road",
}
ALIASES = {}


def asset_available(name):
    return (ASSETS / (name + ".webp")).is_file()


def has_paint(shot):
    location = ALIASES.get(shot.location, shot.location)
    return (
        shot.lighting == "night"
        and location in ENVIRONMENTS
        and asset_available(location)
    )


@lru_cache(maxsize=12)
def plate(w, h, name):
    with Image.open(ASSETS / (name + ".webp")) as f:
        # Keep the environment's authored foreground visible in 1:1/landscape.
        return ImageOps.fit(
            f.convert("RGB"),
            (w, h),
            method=Image.Resampling.LANCZOS,
            centering=(0.5, 0.57),
        )


@lru_cache(maxsize=12)
def sprite(name):
    with Image.open(ASSETS / (name + ".webp")) as f:
        return f.convert("RGBA")


def _add_sprite(
    im,
    name,
    x,
    y,
    height,
    t=0,
    angle=0,
    opacity=1,
    width=None,
    mirror=False,
    shadow=True,
    brightness=1.0,
):
    if not asset_available(name):
        return False
    w, h = im.size
    original = sprite(name)
    height = int(height * h)
    if width is not None:
        sw = int(width * w)
        sh = max(1, round(sw * original.height / original.width))
    else:
        sh = max(2, height)
        sw = max(1, round(sh * original.width / original.height))
    if min(sw, sh) < 2:
        return False
    layer = original.resize((sw, sh), Image.Resampling.LANCZOS)
    if mirror:
        layer = ImageOps.mirror(layer)
    if brightness != 1.0:
        a = layer.getchannel("A")
        layer = (
            ImageEnhance.Brightness(layer.convert("RGB"))
            .enhance(brightness)
            .convert("RGBA")
        )
        layer.putalpha(a)
    if opacity < 0.999:
        layer.putalpha(
            layer.getchannel("A").point([int(v * opacity) for v in range(256)])
        )
    if angle:
        layer = layer.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
    xx = int(w * x - layer.width * 0.5)
    yy = int(h * y - layer.height)
    if shadow:
        mask = Image.new("L", (w, h))
        d = ImageDraw.Draw(mask)
        r = max(2, sw * 0.35)
        d.ellipse(
            (w * x - r, h * y - sh * 0.033, w * x + r, h * y + sh * 0.024), fill=130
        )
        mask = mask.filter(ImageFilter.GaussianBlur(max(2, w // 130)))
        dark = Image.new("RGB", (w, h), (5, 7, 10))
        im.paste(dark, (0, 0), mask)
    im.paste(layer, (xx, yy), layer)
    return True


def _glow(im, x, y, r, amount, t):
    w, h = im.size
    mask = Image.new("L", (w, h))
    d = ImageDraw.Draw(mask)
    r = int(min(w, h) * r)
    light = int(amount * (0.88 + 0.12 * math.sin(t * 5)))
    d.ellipse((w * x - r, h * y - r, w * x + r, h * y + r), fill=light)
    mask = mask.filter(ImageFilter.GaussianBlur(max(3, r // 2)))
    im.paste(Image.new("RGB", (w, h), (228, 163, 76)), (0, 0), mask)


def painted_frame(w, h, shot, t, progress):
    if not has_paint(shot):
        return None
    loc = ALIASES.get(shot.location, shot.location)
    im = plate(w, h, loc).copy()
    u = max(0, min(1, progress))
    ease = u * u * (3 - 2 * u)
    action = shot.action
    role = shot.subject
    if loc == "underbed":
        # The creature is a detailed original illustration with recessed black
        # sockets, individual fingers, hair and fabric. Separate emerging layers.
        extreme = shot.framing == "extreme"
        x = 0.53 + 0.018 * math.sin(t * 0.7)
        y = 0.76 - 0.026 * ease
        _add_sprite(
            im,
            "creature",
            x,
            y,
            0.46 if extreme else 0.39,
            t,
            angle=math.sin(t * 0.75) * 1.1,
            opacity=(0.88 + 0.12 * ease) if extreme else (0.30 + 0.66 * ease),
            width=0.78 if extreme else 0.60,
            shadow=False,
            brightness=0.87 + 0.13 * ease,
        )
        if asset_available("claw") and not extreme and u < 0.43:
            _add_sprite(
                im,
                "claw",
                0.33 + 0.11 * ease,
                0.87 - 0.035 * ease,
                0.19,
                t,
                angle=-5 + math.sin(t * 2) * 2,
                opacity=max(0.0, 0.75 * (1 - u / 0.43)),
                width=0.39 if extreme else 0.27,
                shadow=False,
                brightness=0.68 + 0.1 * ease,
            )
    elif action == "sleep":
        if role != "mother":
            return None
        # Source bed is angled into the room; the sleeping sprite follows the perspective.
        _add_sprite(
            im,
            "mother",
            0.75,
            0.61 + 0.003 * math.sin(t * 2),
            0.23,
            t,
            angle=-3,
            width=0.48,
            shadow=False,
            brightness=0.84,
        )
        _add_sprite(
            im,
            "boy",
            0.24,
            0.84,
            0.44,
            t,
            angle=math.sin(t * 1.9) * 0.5,
            brightness=0.77,
        )
        _glow(im, 0.48, 0.46, 0.17, 32, t)
    elif loc == "door" and role == "door":
        if action == "knock":
            x = 0.84 + 0.066 * math.sin(t * 11)
            angle = -8 + math.sin(t * 11) * 4
            if not _add_sprite(
                im,
                "knock",
                x,
                0.57,
                0.20,
                t,
                angle=angle,
                width=0.34,
                shadow=False,
                brightness=0.72,
            ):
                # Use the actor's arm silhouette if an action atlas is absent.
                _add_sprite(
                    im,
                    "boy",
                    0.68,
                    0.89,
                    0.63,
                    t,
                    angle=math.sin(t * 11) * 1.5,
                    brightness=0.76,
                )
        # Pausing on a closed entrance intentionally has no actor, unlike the knock.
    elif role == "shadow":
        _add_sprite(
            im,
            "creature",
            0.65,
            0.82,
            0.46,
            t,
            angle=math.sin(t * 0.7) * 1.5,
            opacity=0.7 + 0.27 * ease,
            width=0.45,
            shadow=False,
            brightness=0.79,
        )
        _add_sprite(im, "boy", 0.22, 0.88, 0.48, t, angle=-2, brightness=0.76)
    elif role == "environment":
        if loc == "village":
            _add_sprite(
                im,
                "elder",
                0.49,
                0.77,
                0.31,
                t,
                angle=math.sin(t * 2) * 0.7,
                brightness=0.71,
            )
    elif role in ("boy", "girl", "traveler", "elder", "mother"):
        # The initial art kit has a young man and an elder. For another named
        # protagonist (e.g. a girl), fall back to procedural illustration rather
        # than silently swapping their identity.
        if role in ("girl", "mother"):
            return None
        name = "elder" if role == "elder" else "boy"
        x = 0.30 if loc == "door" else 0.46
        y = 0.84
        height = 0.52 if loc == "door" else 0.43
        if action in ("walk", "run", "reach", "look"):
            if asset_available("creep") and name == "boy":
                name = "creep"
            x = 0.22 + 0.3 * ease
            y = 0.87 - 0.076 * ease
            height = 0.56 - 0.09 * ease
        if shot.framing in ("close", "extreme"):
            if name != "elder" and asset_available("portrait"):
                name = "portrait"
                x = 0.38
                y = 0.91
                height = 0.78
            else:
                x = 0.36
                y = 0.91
                height = 0.76
        if shot.framing == "over":
            x = 0.32
            height = 0.64
            y = 0.91
        bob = 0.005 * math.sin(t * (5 if action in ("walk", "run") else 1.9))
        tilt = math.sin(t * 1.7) * (2.5 if action in ("run", "reach", "walk") else 0.6)
        _add_sprite(
            im,
            name,
            x,
            y + bob,
            height,
            t,
            angle=tilt,
            brightness=0.85 if loc == "door" else 0.77,
            shadow=name != "portrait",
        )
    elif role == "animal":
        return None
    # Motivated practical lamps illuminate naturally while foreground atmosphere
    # and camera motion remain separately adjustable in director_effects.
    if loc == "village":
        _glow(im, 0.24, 0.46, 0.12, 13, t)
    elif loc == "kitchen":
        _glow(im, 0.61, 0.57, 0.18, 29, t)
    return im
