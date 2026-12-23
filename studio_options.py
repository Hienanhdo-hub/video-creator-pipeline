"""Shared video settings and documented adapters for the pinned LumReels catalog."""

from dataclasses import dataclass, asdict
import re

RATIOS = {"9:16": (9, 16), "16:9": (16, 9), "1:1": (1, 1), "4:3": (4, 3), "3:4": (3, 4)}
RESOLUTIONS = ("720p", "1080p")
FPS_OPTIONS = (24, 30)


@dataclass(frozen=True)
class StyleProfile:
    id: str
    theme: str
    accent: str
    description: str
    effect: str
    motif: str = "village"


# Each profile adapts an ACTUAL upstream guidance ID to the original local renderer;
# it is not a claim that the upstream native scene generator has been run.
PROFILES = {
    "003": StyleProfile(
        "003", "flat", "#e9af71", "Hoạt hình phẳng, phòng, vật thể, thời gian", "clean", "clock"
    ),
    "004": StyleProfile(
        "004", "mystery", "#b83d46", "Hồ sơ bí ẩn, tương phản lạnh, mưa và dấu đỏ", "rain", "door"
    ),
    "011": StyleProfile(
        "011", "paper", "#d5a467", "Giấy cắt dán, minh hoạ giải thích", "paper", "book"
    ),
    "012": StyleProfile("012", "ink", "#b8c7ba", "Thủy mặc, núi và bút lông", "mist", "village"),
    "022": StyleProfile(
        "022", "vhs", "#a7d5b5", "Analog kinh dị, scanlines, nhiễu CRT", "vhs", "creature"
    ),
    "024": StyleProfile("024", "torch", "#ffbd73", "Vách tối, ánh đuốc, nét khắc", "torch", "jar"),
    "025": StyleProfile(
        "025",
        "woodblock",
        "#ead4a0",
        "Tranh khắc gỗ dân gian, bảng màu chàm và vàng",
        "woodblock",
        "village",
    ),
    "029": StyleProfile(
        "029", "noir", "#d5e9e6", "Phim kinh dị đơn sắc, bóng dài", "noir", "stairs"
    ),
    "032": StyleProfile(
        "032", "shadow", "#edb86b", "Rối bóng giấy, màn hổ phách", "shadow", "door"
    ),
    "035": StyleProfile(
        "035", "rain", "#b8e4ee", "Đêm mưa, vệt nước và ánh đèn", "rain", "village"
    ),
    "059": StyleProfile(
        "059", "wind", "#c8e8bb", "Phong cảnh gió lộng, hạt bụi/mây dịch chuyển", "wind", "village"
    ),
    "077": StyleProfile(
        "077", "sketch", "#d6b185", "Nét bút bi, nét cọ và rung khung nhẹ", "paper", "book"
    ),
    "086": StyleProfile(
        "086", "moon", "#b8d9d8", "Vector viền đậm dưới ánh trăng", "moon", "village"
    ),
    "092": StyleProfile(
        "092", "cyan", "#9fe0e8", "Cyanotype xanh đậm, hạt sáng và mép in", "cyan", "village"
    ),
    "129": StyleProfile(
        "129", "lantern", "#f0b065", "Đèn kéo quân, hoa văn bóng quay", "lantern", "incense"
    ),
}


def dimensions(ratio: str, resolution: str) -> tuple[int, int]:
    if ratio not in RATIOS or resolution not in RESOLUTIONS:
        raise ValueError("Unsupported ratio or resolution")
    x, y = RATIOS[ratio]
    base = 720 if resolution == "720p" else 1080
    # 720p/1080p denote the short side. All dimensions are even for H.264.
    scale = base / min(x, y)
    return round(x * scale / 2) * 2, round(y * scale / 2) * 2


def choose_style(style: str, text: str) -> StyleProfile:
    if style != "auto":
        if style not in PROFILES:
            raise ValueError("Unsupported local animation style")
        return PROFILES[style]
    text = text.lower()
    if re.search(r"ma xó|ma quỷ|kinh dị|bóng ma|rợn người|oan hồn", text):
        return PROFILES["025"]
    if re.search(r"truyền thuyết|dân gian|thần thoại", text):
        return PROFILES["025"]
    if re.search(r"mưa|bão|bí ẩn", text):
        return PROFILES["004"]
    if re.search(r"thiên nhiên|núi|rừng|gió", text):
        return PROFILES["059"]
    if re.search(r"kiến thức|hướng dẫn|giải thích|bài học", text):
        return PROFILES["011"]
    return PROFILES["003"]


def style_data(profile: StyleProfile) -> dict:
    return asdict(profile)
