"""Free worker: procedural animated illustration, offline speech and subtitles.

Deliberately separate from the full Blender/HyperFrames workflow. Render only
bounded preview-quality profiles, using no browser or external voice service.
"""

import argparse
import json
import math
import os
import random
import re
import subprocess
import sys
from pathlib import Path

from studio_options import dimensions, PROFILES

ROOT = Path(__file__).resolve().parent
LITE_STYLES = {"003", "004", "022", "025", "086"}
MAX_SECONDS = 30
MAX_WORDS = 90
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def progress(phase, percent, detail):
    print(
        "STUDIO_PROGRESS "
        + json.dumps(
            dict(phase=phase, percent=percent, detail=detail), ensure_ascii=False
        ),
        flush=True,
    )


def ff(*args):
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-filter_threads",
            "1",
            "-filter_complex_threads",
            "1",
            *map(str, args),
        ],
        check=True,
    )


def split_script(text):
    text = re.sub(
        r"\[Chuyển sang giọng nhân vật[^\]]*\]|\[Quay lại giọng kể[^\]]*\]", "", text
    )
    text = " ".join(
        line.strip().replace("**", "")
        for line in text.splitlines()
        if line.strip()
        and not re.match(r"^\s*(#|\[\d+:\d+|[*(\s]*(?:SFX|BGM|MUSIC)\s*:)", line, re.I)
    )
    parts = []
    for sentence in re.split(r"(?<=[.!?…])\s+", text):
        words = sentence.split()
        parts.extend(" ".join(words[i : i + 14]) for i in range(0, len(words), 14))
    if not parts or sum(len(p.split()) for p in parts) > MAX_WORDS:
        raise ValueError("Free worker script must contain 1–90 spoken words.")
    return parts


def srt_time(t):
    ms = round(t * 1000)
    return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"


def wrap(text, font, width):
    out, line = [], ""
    for word in text.split():
        candidate = (line + " " + word).strip()
        if line and font.getlength(candidate) > width:
            out.append(line)
            line = word
        else:
            line = candidate
    if line:
        out.append(line)
    return out


def palette(style):
    return {
        "003": ("#1a2734", "#30495c", "#78978c", "#e9af71", "#d7e5d9"),
        "004": ("#111923", "#243749", "#496575", "#c4514d", "#ccd9ec"),
        "022": ("#0a1a1c", "#1c3632", "#477769", "#a7d5b5", "#c1dbbb"),
        "025": ("#1c2737", "#37485a", "#879074", "#ead4a0", "#edce96"),
        "086": ("#132535", "#294b62", "#5e9aac", "#b8d9d8", "#ddecf0"),
    }[style]


def scene_kind(text, index):
    t = text.lower()
    if re.search(r"gầm giường|giường|mẹ ngủ|phòng", t):
        return "room"
    if re.search(r"cửa|gõ|bước|bóng", t):
        return "door"
    if re.search(r"đèn|lửa|nến", t):
        return "lantern"
    return "village" if index % 2 == 0 else "landscape"


def art(draw, w, h, t, text, index, style):
    bg, mid, light, accent, moon = palette(style)
    rng = random.Random(index * 313 + 49)
    drift = math.sin(t * 0.37) * 12
    # Background gradients in fixed-width bands, mountain silhouettes, parallax.
    draw.rectangle((0, 0, w, h), fill=bg)
    draw.ellipse(
        (w * 0.67 + drift, h * 0.13, w * 0.84 + drift, h * 0.13 + w * 0.17), fill=moon
    )
    for k in range(3):
        y = h * (0.52 + k * 0.10)
        pts = (
            [(0, h)]
            + [
                (
                    i * w / 12,
                    y
                    + rng.uniform(-h * 0.13, h * 0.04)
                    + math.sin(t * 0.25 + k) * (k + 1) * 4,
                )
                for i in range(13)
            ]
            + [(w, h)]
        )
        draw.polygon(pts, fill=(mid, light, bg)[k])
    kind = scene_kind(text, index)
    ground = h * 0.75
    if kind == "village":
        for i in range(4):
            x = w * (0.14 + i * 0.22) + drift * (i + 1) / 4
            y = ground - w * (0.16 + i % 2 * 0.035)
            sz = w * 0.17
            draw.rectangle(
                (x - sz * 0.45, y, x + sz * 0.45, ground),
                fill=mid,
                outline=light,
                width=2,
            )
            draw.polygon(
                [(x - sz * 0.61, y), (x, y - sz * 0.62), (x + sz * 0.61, y)],
                fill=bg,
                outline=light,
            )
            flick = 0.5 + 0.5 * math.sin(t * 3 + i)
            draw.rectangle(
                (x - sz * 0.15, y + sz * 0.22, x + sz * 0.15, y + sz * 0.49),
                fill=accent if flick > 0.18 else mid,
            )
        for x in (w * 0.06, w * 0.94):
            draw.line(
                (x, ground, x + drift * 0.25, h * 0.3), fill=bg, width=max(3, w // 30)
            )
    elif kind in ("door", "room"):
        draw.rectangle(
            (w * 0.09, h * 0.23, w * 0.91, h * 0.84), fill=mid, outline=light, width=3
        )
        for n in range(1, 7):
            x = w * (0.09 + n * 0.82 / 7)
            draw.line((x, h * 0.23, x, h * 0.84), fill=bg, width=2)
        draw.rectangle(
            (w * 0.28, h * 0.33, w * 0.72, ground), fill=bg, outline=accent, width=3
        )
        opening = w * (0.04 + 0.035 * (1 + math.sin(t * 0.9)))
        draw.polygon(
            [
                (w * 0.28, h * 0.33),
                (w * 0.70 - opening, h * 0.36),
                (w * 0.70 - opening, ground),
                (w * 0.28, ground),
            ],
            fill=mid,
            outline=light,
        )
        draw.ellipse(
            (w * 0.61 - opening, h * 0.57, w * 0.635 - opening, h * 0.57 + w * 0.025),
            fill=accent,
        )
        # A moving shadow becomes visible under the door or bed.
        x = w * 0.53 + math.sin(t * 0.7) * w * 0.07
        draw.ellipse(
            (x - w * 0.13, ground - w * 0.035, x + w * 0.13, ground + w * 0.3), fill=bg
        )
        if kind == "room":
            draw.rectangle(
                (w * 0.15, h * 0.53, w * 0.83, h * 0.70),
                fill=light,
                outline=bg,
                width=3,
            )
            draw.rectangle(
                (w * 0.12, h * 0.70, w * 0.87, h * 0.76),
                fill=mid,
                outline=accent,
                width=2,
            )
            draw.ellipse(
                (x - w * 0.045, h * 0.76, x - w * 0.02, h * 0.76 + w * 0.018),
                fill=accent,
            )
            draw.ellipse(
                (x + w * 0.02, h * 0.76, x + w * 0.045, h * 0.76 + w * 0.018),
                fill=accent,
            )
    elif kind == "lantern":
        cx = w * 0.5 + math.sin(t * 1.2) * w * 0.04
        for i in range(5, 0, -1):
            r = w * (0.05 + i * 0.046)
            draw.ellipse(
                (cx - r, h * 0.49 - r, cx + r, h * 0.49 + r), outline=accent, width=1
            )
        draw.rectangle(
            (cx - w * 0.08, h * 0.36, cx + w * 0.08, h * 0.62), outline=accent, width=4
        )
        draw.polygon(
            [
                (cx, h * 0.41 + math.sin(t * 9) * 7),
                (cx - w * 0.038, h * 0.54),
                (cx + w * 0.038, h * 0.54),
            ],
            fill=moon,
        )
    else:
        for i in range(8):
            x = rng.uniform(0, w)
            y = rng.uniform(h * 0.52, h * 0.81)
            draw.line(
                (x, y, x + math.sin(t + i) * w * 0.025, y - h * 0.17), fill=bg, width=3
            )
    # Animated particles, fog/rain and scan lines. Different styles change drawing,
    # palette and motion rather than just a label.
    for i in range(35):
        x = (rng.uniform(0, w) + t * (8 + i % 5)) % w
        y = (rng.uniform(0, h) + t * (30 if style in ("004", "022") else -7)) % h
        if style in ("004", "022"):
            draw.line((x, y, x - 4, y + 14), fill=light, width=1)
        else:
            r = 1 + i % 2
            draw.ellipse((x - r, y - r, x + r, y + r), fill=accent)
    if style == "022":
        for y in range(0, h, 5):
            draw.line((0, y, w, y), fill=bg, width=1)
        y = (t * 83) % h
        draw.rectangle((0, y, w, y + 2), fill=light)
    elif style == "025":
        for i in range(25):
            x = rng.uniform(0, w)
            y = rng.uniform(h * 0.78, h)
            draw.line((x, y, x + 13, y - 5), fill=light, width=1)
    # Foreground vignette strips and cinematic letterbox.
    draw.rectangle((0, 0, w, h * 0.075), fill=bg)
    draw.rectangle((0, h * 0.86, w, h), fill=bg)


def main():
    from PIL import Image, ImageDraw, ImageFont

    p = argparse.ArgumentParser()
    p.add_argument("--script", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--title", required=True)
    p.add_argument("--ratio", default="9:16")
    p.add_argument("--duration", type=float)
    p.add_argument("--style", default="auto")
    p.add_argument("--no-captions", action="store_true")
    p.add_argument("--no-sfx", action="store_true")
    p.add_argument("--music", choices=["ambient", "none"], default="ambient")
    p.add_argument("--background-level", type=float, default=0.65)
    a = p.parse_args()
    if a.style not in LITE_STYLES | {"auto"} or (
        a.duration is not None and not 3 <= a.duration <= MAX_SECONDS
    ):
        raise ValueError("Unsupported free profile")
    a.work.mkdir(parents=True, exist_ok=True)
    text = a.script.read_text(encoding="utf-8")
    parts = split_script(text)
    style = (
        a.style
        if a.style != "auto"
        else ("025" if re.search(r"làng|ma|đêm|truyền thuyết", text.lower()) else "003")
    )
    (a.work / "phrases.json").write_text(json.dumps(parts, ensure_ascii=False))
    progress("voice", 8, "Piper tiếng Việt offline")
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "lite_voice.py"),
            str(a.model),
            str(a.work / "phrases.json"),
            str(a.work),
        ],
        check=True,
    )
    cues = json.loads((a.work / "cues.json").read_text())
    speech_end = cues[-1]["end"] + 0.12
    length = (
        a.duration if a.duration is not None else min(MAX_SECONDS, speech_end + 0.45)
    )
    rate = max(1.0, speech_end / max(0.1, length - 0.25))
    if rate > 1.55:
        raise ValueError("Lời đọc quá dài cho thời lượng; rút ngắn kịch bản.")
    for cue in cues:
        cue["start"] /= rate
        cue["end"] /= rate
    srt = (
        "\n\n".join(
            f"{i+1}\n{srt_time(c['start'])} --> {srt_time(c['end'])}\n{c['text']}"
            for i, c in enumerate(cues)
        )
        + "\n"
    )
    (a.work / "captions.srt").write_text(srt)
    W, H = dimensions(a.ratio, "720p")
    # Render artwork at 360px short edge and scale to 720p. Drawing at half
    # resolution preserves capacity; captions/title are drawn in that canvas.
    w, h = W // 2, H // 2
    fps = 24
    font = ImageFont.truetype(BOLD, max(15, min(w, h) // 21))
    small = ImageFont.truetype(FONT, max(11, min(w, h) // 29))
    progress("render", 38, "Vẽ chuyển động vector Lite")
    video = a.work / "silent.mp4"
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-filter_threads",
        "1",
        "-f",
        "rawvideo",
        "-pixel_format",
        "rgb24",
        "-video_size",
        f"{w}x{h}",
        "-framerate",
        str(fps),
        "-i",
        "pipe:0",
        "-vf",
        f"scale={W}:{H}:flags=bicubic",
        "-c:v",
        "libx264",
        "-threads",
        "1",
        "-preset",
        "ultrafast",
        "-crf",
        "21",
        "-pix_fmt",
        "yuv420p",
        "-an",
        str(video),
    ]
    total = math.ceil(length * fps)
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        idx = 0
        for i in range(total):
            t = i / fps
            while idx + 1 < len(cues) and t >= cues[idx + 1]["start"]:
                idx += 1
            im = Image.new("RGB", (w, h))
            draw = ImageDraw.Draw(im)
            cue = cues[idx]
            art(draw, w, h, t, cue["text"], idx, style)
            draw.text((w * 0.05, h * 0.02), a.title[:45], font=small, fill="#f4eee2")
            draw.text(
                (w * 0.95, h * 0.02),
                f"{idx+1:02} / {len(cues):02}",
                font=small,
                fill="#f4eee2",
                anchor="ra",
            )
            if not a.no_captions:
                lines = wrap(cue["text"], font, w * 0.88)
                step = font.size * 1.23
                y = h * 0.83 - step * (len(lines) - 1)
                draw.rounded_rectangle(
                    (w * 0.025, y - 8, w * 0.975, h * 0.89), radius=7, fill="#101817"
                )
                for line in lines:
                    draw.text(
                        (w * 0.5, y), line, font=font, fill="#fff7e8", anchor="mt"
                    )
                    y += step
            proc.stdin.write(im.tobytes())
            if i and i % max(1, total // 8) == 0:
                progress("render", 38 + 47 * i / total, "Đang vẽ khung hình")
    finally:
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError("Video encoder failed")
    progress("mix", 88, "Ghép giọng đọc, âm thanh và hình ảnh")
    args = ["-i", video, "-i", a.work / "speech.wav"]
    filters = [f"[1:a]atempo={rate:.5f},apad,atrim=0:{length}[voice]"]
    audio = "voice"
    mix = "[voice]"
    count = 1
    if a.music == "ambient":
        args += [
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency=55:sample_rate=22050:duration={length}",
        ]
        filters.append(
            f"[2:a]volume={a.background_level*.08},afade=t=in:d=0.4,afade=t=out:st={max(0,length-.4)}:d=0.4[bed]"
        )
        mix += "[bed]"
        count += 1
    if not a.no_sfx:
        args += [
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=110:sample_rate=22050:duration=0.24",
        ]
        delay = int(min(length * 0.55, cues[min(1, len(cues) - 1)]["start"]) * 1000)
        filters.append(
            f"[{count+1}:a]volume={a.background_level*.18},afade=t=out:st=0.03:d=0.20,adelay={delay},apad,atrim=0:{length}[fx]"
        )
        mix += "[fx]"
        count += 1
    if count > 1:
        filters.append(f"{mix}amix=inputs={count}:normalize=0:duration=first[audio]")
        audio = "audio"
    ff(
        *args,
        "-filter_complex",
        ";".join(filters),
        "-map",
        "0:v",
        "-map",
        f"[{audio}]",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "96k",
        "-threads",
        "1",
        "-t",
        f"{length:.4f}",
        "-movflags",
        "+faststart",
        a.out,
    )
    progress("qa", 96, "Kiểm tra MP4")
    probe = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_streams",
                "-show_format",
                "-of",
                "json",
                str(a.out),
            ]
        )
    )
    v = next(s for s in probe["streams"] if s["codec_type"] == "video")
    audio = next(s for s in probe["streams"] if s["codec_type"] == "audio")
    duration = float(probe["format"]["duration"])
    assert (
        v["width"],
        v["height"],
        v["r_frame_rate"],
        v["codec_name"],
        audio["codec_name"],
    ) == (W, H, "24/1", "h264", "aac")
    assert abs(duration - length) < 0.15
    ff("-threads", "1", "-i", a.out, "-f", "null", "-")
    (a.work / "qa.json").write_text(
        json.dumps(
            dict(
                width=W,
                height=H,
                fps=fps,
                duration=duration,
                seconds=duration,
                codec="h264",
                audio="aac",
                size_bytes=a.out.stat().st_size,
                size=a.out.stat().st_size,
                profile="lite",
                voice="piper",
                artwork_short_edge=360,
                style=style,
            )
        )
    )
    # Remove private intermediate speech and silent video; preserve MP4 + captions.
    for name in ("speech.wav", "silent.mp4", "phrases.json", "cues.json"):
        (a.work / name).unlink(missing_ok=True)
    progress("complete", 99, "Video đã được kiểm tra")


if __name__ == "__main__":
    main()
