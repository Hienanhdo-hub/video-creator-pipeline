"""Free worker: procedural animated illustration, offline speech and subtitles.

Deliberately separate from the full Blender/HyperFrames workflow. Render only
bounded preview-quality profiles, using no browser or external voice service.
"""

import argparse
import json
import math
import re
import subprocess
import sys
from pathlib import Path

from studio_options import dimensions
from story_lite import MAX_WORDS, split_script, plan_shots, render_frame
from director_effects import DirectorEffects, draw_caption, transition_frame

ROOT = Path(__file__).resolve().parent
LITE_STYLES = {"003", "004", "022", "025", "086"}
MAX_SECONDS = 30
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


def active_caption(cue, t):
    return cue["start"] <= t < cue["end"]


def visual_cues(parts, length):
    """For muted previews only: estimated shot pacing, not voice timestamps."""
    weights = [max(3, len(p.split())) for p in parts]
    total = sum(weights)
    t = 0.0
    cues = []
    for p, weight in zip(parts, weights):
        span = length * weight / total
        cues.append(
            {"text": p, "start": t, "end": t + max(span * 0.82, min(span, 0.25))}
        )
        t += span
    return cues


def main():
    from PIL import Image, ImageDraw, ImageFont

    p = argparse.ArgumentParser()
    p.add_argument("--script", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--model", type=Path)
    p.add_argument(
        "--visual-only",
        action="store_true",
        help="Silent story preview; estimated cue timing",
    )
    p.add_argument("--title", required=True)
    p.add_argument("--ratio", default="9:16")
    p.add_argument("--duration", type=float)
    p.add_argument("--style", default="auto")
    p.add_argument("--no-captions", action="store_true")
    p.add_argument("--no-sfx", action="store_true")
    p.add_argument(
        "--music",
        choices=["ambient", "none"],
        default="none",
        help="Legacy option; Lite does not synthesize music",
    )
    p.add_argument("--background-level", type=float, default=0.65)
    p.add_argument(
        "--effects-json", default="{}", help="Validated director effects JSON"
    )
    a = p.parse_args()
    effects = DirectorEffects.model_validate_json(a.effects_json)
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
    shots = plan_shots(parts)
    if a.visual_only:
        length = a.duration or min(
            MAX_SECONDS, max(3, sum(len(p.split()) for p in parts) / 2.8)
        )
        cues = visual_cues(parts, length)
        rate = 1.0
        progress(
            "storyboard",
            14,
            "Bản nháp hình ảnh không âm thanh; canh cảnh theo ước tính",
        )
    else:
        if a.model is None:
            raise ValueError("Piper model required for the existing narration provider")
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
            a.duration
            if a.duration is not None
            else min(MAX_SECONDS, speech_end + 0.45)
        )
        rate = max(1.0, speech_end / max(0.1, length - 0.25))
        if rate > 1.55:
            raise ValueError("Lời đọc quá dài cho thời lượng; rút ngắn kịch bản.")
        for cue in cues:
            cue["start"] /= rate
            cue["end"] /= rate
    if len(cues) != len(shots):
        raise ValueError("Number of narration cues does not match storyboard")
    srt = (
        "\n\n".join(
            f"{i+1}\n{srt_time(c['start'])} --> {srt_time(c['end'])}\n{c['text']}"
            for i, c in enumerate(cues)
        )
        + "\n"
    )
    (a.work / "captions.srt").write_text(srt)
    W, H = dimensions(a.ratio, "720p")
    # 480px internal artwork, streamed one frame at a time to keep memory bounded.
    w, h = W * 2 // 3 // 2 * 2, H * 2 // 3 // 2 * 2
    fps = 24
    progress("render", 38, "Dựng tranh, diễn xuất và hiệu ứng đạo diễn Lite")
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
        "veryfast",
        "-crf",
        "22",
        "-pix_fmt",
        "yuv420p",
        "-an",
        str(video),
    ]
    total = math.ceil(length * fps)
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        idx = 0
        last_frame = previous = None
        for i in range(total):
            t = i / fps
            old_idx = idx
            while idx + 1 < len(cues) and t >= cues[idx + 1]["start"]:
                idx += 1
            if old_idx != idx:
                previous = last_frame
            cue = cues[idx]
            start = cue["start"]
            stop = cues[idx + 1]["start"] if idx + 1 < len(cues) else length
            im = render_frame(
                w,
                h,
                shots[idx],
                style,
                t - start,
                (t - start) / max(0.01, stop - start),
                effects,
            )
            # Transition blends picture only, never old captions; keep one prior frame.
            last_frame = im.copy()
            im = transition_frame(previous, im, t - start, stop - start, effects)
            if not a.no_captions and active_caption(cue, t):
                draw_caption(im, cue["text"], effects)
            proc.stdin.write(im.tobytes())
            if i and i % max(1, total // 8) == 0:
                progress("render", 38 + 47 * i / total, "Đang vẽ khung hình")
    finally:
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError("Video encoder failed")
    if a.visual_only:
        progress("mix", 88, "Xuất video không âm thanh")
        ff(
            "-i",
            video,
            "-map",
            "0:v",
            "-c:v",
            "copy",
            "-an",
            "-movflags",
            "+faststart",
            a.out,
        )
    else:
        progress("mix", 88, "Ghép giọng đọc với video")
        # Existing user-selected narration provider only. No generated music or
        # effects: those require a separately authorized audio source.
        ff(
            "-i",
            video,
            "-i",
            a.work / "speech.wav",
            "-af",
            f"atempo={rate:.5f},apad,atrim=0:{length}",
            "-map",
            "0:v",
            "-map",
            "1:a",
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
    audio = next((s for s in probe["streams"] if s["codec_type"] == "audio"), None)
    duration = float(probe["format"]["duration"])
    assert (
        v["width"],
        v["height"],
        v["r_frame_rate"],
        v["codec_name"],
    ) == (W, H, "24/1", "h264")
    assert (audio is None) if a.visual_only else audio["codec_name"] == "aac"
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
                audio="none" if a.visual_only else "aac",
                size_bytes=a.out.stat().st_size,
                size=a.out.stat().st_size,
                profile="lite",
                voice="silent" if a.visual_only else "piper",
                artwork_short_edge=min(w, h),
                shot_count=len(shots),
                engine="story-lite-v3",
                effects=effects.model_dump(),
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
