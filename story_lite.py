"""Bounded, original illustrated story engine for Lite (no network or model calls).

A deterministic Vietnamese shot grammar, not a general video generation model.
The same planner powers the storyboard and renderer. Characters carry consistent
wardrobe and silhouette; actions block different subjects and compositions.
"""

from dataclasses import dataclass, asdict
from functools import lru_cache
import math
import random
import re
import unicodedata

from PIL import Image, ImageDraw, ImageFilter
from director_effects import DEFAULT, apply_effects, camera_frame
from painted_story import painted_frame


MAX_WORDS = 90


def spoken_text(raw):
    raw = re.sub(
        r"\[(?:Chuyển sang giọng nhân vật|Quay lại giọng kể)[^\]]*\]",
        "",
        raw,
        flags=re.I,
    )
    raw = re.sub(r"</?(?:CHAR|NARRATOR|VOICE)(?:\s[^>]*)?>", "", raw, flags=re.I)
    lines = []
    for line in raw.splitlines():
        line = line.strip().replace("**", "")
        if not line or re.match(
            r"^(?:#|\[\d+:\d+|[*(\s]*(?:SFX|BGM|MUSIC|SCENE|CẢNH|HÌNH ẢNH)\s*:)",
            line,
            re.I,
        ):
            continue
        line = re.sub(
            r"^\s*(?:NGƯỜI KỂ|NARRATOR|CHAR|LỜI THOẠI)\s*:\s*", "", line, flags=re.I
        )
        if line:
            lines.append(line)
    return " ".join(lines)


def split_script(raw):
    parts = []
    text = spoken_text(raw)
    # Prefer a meaningful sentence or clause; only subdivide very long clauses.
    for sentence in re.split(r"(?<=[.!?…])\s+|(?<=;)\s+", text):
        words = sentence.split()
        if not words:
            continue
        # A 22-word line is easier to block as two meaningful clauses.
        if len(words) > 16 and "," in sentence:
            clauses = re.split(r"(?<=,)\s+", sentence)
        else:
            clauses = [sentence]
        for clause in clauses:
            words = clause.split()
            parts.extend(" ".join(words[i : i + 16]) for i in range(0, len(words), 16))
    if not parts or sum(len(p.split()) for p in parts) > MAX_WORDS:
        raise ValueError("Free worker script must contain 1–90 spoken words.")
    return parts


def fold(s):
    return "".join(
        c
        for c in unicodedata.normalize("NFD", s.lower().replace("đ", "d"))
        if unicodedata.category(c) != "Mn"
    )


def has(t, terms):
    return any(
        re.search(r"(?<!\w)" + re.escape(s) + r"(?!\w)", t) for s in terms.split("|")
    )


@dataclass(frozen=True)
class Shot:
    text: str
    location: str
    subject: str
    action: str
    framing: str
    lighting: str
    mood: str
    note: str


LOCATION = {
    "village": "Bản làng / nhà gỗ",
    "door": "Cửa gỗ",
    "bedroom": "Trong buồng",
    "underbed": "Gầm giường",
    "forest": "Rừng / núi",
    "river": "Bờ suối",
    "market": "Phố / chợ",
    "desk": "Bàn làm việc",
    "kitchen": "Gian bếp",
    "sea": "Bờ biển",
    "room": "Trong nhà",
    "road": "Con đường",
    "field": "Đồng ruộng",
    "grave": "Nghĩa địa",
}
ACTION = {
    "establish": "Toàn cảnh mở không gian",
    "knock": "Tiếng gõ / cửa rung",
    "listen": "Lắng nghe, quay đầu",
    "reach": "Vươn tay / chạm vật",
    "sleep": "Nhân vật đang ngủ",
    "reveal": "Lộ diện trong bóng tối",
    "walk": "Di chuyển qua không gian",
    "run": "Chạy / lùi lại",
    "look": "Nhìn chăm chú",
    "hold": "Cầm, quan sát vật",
    "speak": "Nhân vật đối thoại",
    "observe": "Quan sát",
    "light": "Thắp đèn",
    "work": "Cử chỉ làm việc",
    "pause": "Dừng lại, giữ nhịp",
}
FRAMING = {
    "wide": "Toàn cảnh",
    "medium": "Trung cảnh",
    "close": "Cận cảnh",
    "low": "Góc sát sàn",
    "over": "Qua vai",
    "extreme": "Đặc tả",
}


def plan_shots(parts):
    alltext = fold(" ".join(parts))
    mood = (
        "horror"
        if has(
            alltext,
            "ma|quy|dem|toi|bong|kinh hoang|run ray|so hai|nua dem|tieng go|am anh",
        )
        else "calm"
    )
    lighting = (
        "night" if mood == "horror" or has(alltext, "dem|trang|toi muon") else "day"
    )
    role = (
        "girl"
        if has(alltext, "lan|co gai|co be|nguoi phu nu|em gai")
        else "boy" if has(alltext, "nam|cau be|cau|dua tre|con trai") else "traveler"
    )
    prev = "village" if mood == "horror" else "road"
    shots = []
    for i, text in enumerate(parts):
        t = fold(text)
        if has(t, "sang som|ban ngay|binh minh|nang"):
            lighting = "day"
        if has(t, "nua dem|ban dem|dem|troi toi|trang"):
            lighting = "night"
        if has(t, "gam giuong|duoi giuong|duoi gam") or (
            prev == "underbed"
            and has(t, "giong noi|vang len|thi tham|con khong mo cua")
        ):
            loc = "underbed"
        elif has(t, "me ngu|dang ngu|giuong|chan men|phong ngu"):
            loc = "bedroom"
        elif has(t, "cua so|cua ra vao|go cua|ngoai cua|mo cua|cua|tay nam"):
            loc = "door"
        elif has(t, "suoi|song|bo song|nuoc chay|ho nuoc|cau tre"):
            loc = "river"
        elif has(t, "rung|cay co thu|nui|cay rung|hai thuoc"):
            loc = "forest"
        elif has(t, "bien|song bien|bai cat|thuyen"):
            loc = "sea"
        elif has(t, "bep|noi com|bep lua|chao|nau an"):
            loc = "kitchen"
        elif has(t, "cho|phien cho|pho|cua hang"):
            loc = "market"
        elif has(t, "ban lam viec|may tinh|sach|van phong|viet thu"):
            loc = "desk"
        elif has(t, "mo|nghia dia|bia mo"):
            loc = "grave"
        elif has(t, "dong ruong|ruong|lua|canh dong"):
            loc = "field"
        elif has(t, "lang|ban lang|ngoi nha|mai nha|nha san"):
            loc = "village"
        elif has(t, "con duong|duong mon|loi di"):
            loc = "road"
        elif has(t, "trong nha|can phong|den ngay|den dau"):
            loc = "room"
        else:
            loc = prev
        if has(t, "gam giuong|duoi giuong|duoi gam"):
            action, subject, frame = "reveal", "shadow", "low"
        elif has(t, "dang ngu|me ngu|nam ngu|ngoi ngu"):
            action, subject, frame = (
                "sleep",
                "mother" if has(t, "me|ba") else role,
                "medium",
            )
        elif has(t, "go cua|tieng go|tieng dap"):
            action, subject, frame = "knock", "door", "close" if i else "wide"
        elif has(t, "goi|nghe|tieng noi|lang nghe|tieng dong"):
            action, subject, frame = "listen", role, "close" if i else "medium"
        elif has(t, "chay|bo chay|lao di|lu i|lui lai"):
            action, subject, frame = "run", role, "medium"
        elif has(t, "mo cua|cham|vuon tay|voi tay|nhat"):
            action, subject, frame = "reach", role, "over"
        elif has(t, "thap den|cham lua|dot nen"):
            action, subject, frame = "light", role, "close"
        elif has(t, "hai thuoc|cam|mang|om|nhat duoc"):
            action, subject, frame = "hold", role, "medium"
        elif has(t, "buoc|di vao|len duong|buoc di|di qua|di den|qua cau"):
            action, subject, frame = "walk", role, "wide"
        elif has(t, "con nai|con meo|con cho|con chim|con vat"):
            action, subject, frame = "observe", "animal", "medium"
        elif has(t, "bong den|bong nguoi|mat do|lo dien|quy|ma x o|ma xo"):
            action, subject, frame = "reveal", "shadow", "medium"
        elif has(t, "nhin|thay|quay sang|ngoanh|phat hien"):
            action, subject, frame = "look", role, "over"
        elif has(t, "noi|hoi|dap|dan rang|dan|ke rang"):
            action, subject, frame = (
                "speak",
                "elder" if has(t, "nguoi gia|ong|ba lao") else role,
                "medium",
            )
        elif has(t, "viet|doc sach|nau|lam viec|go phim"):
            action, subject, frame = "work", role, "medium"
        elif i == 0 or loc != prev:
            action, subject, frame = "establish", "environment", "wide"
        else:
            action, subject, frame = "pause", role, "medium" if i % 2 else "close"
        if loc == "underbed":
            action, subject, frame = (
                "reveal",
                "shadow",
                ("extreme" if prev == "underbed" else "low"),
            )
        elif loc == "bedroom" and has(t, "me|ngu"):
            action, subject, frame = "sleep", "mother", "medium"
        elif loc == "bedroom" and action == "listen" and has(t, "ben canh"):
            action, subject, frame = "look", role, "over"
        if action == "knock" and has(t, "dung lai|im lang|im bat"):
            action, subject, frame = "pause", "door", "close"
        if action == "pause" and has(t, "dung len tieng|tuyet doi|dung noi"):
            action, subject, frame = "listen", role, "extreme"
        elif (
            loc == "door"
            and action == "listen"
            and shots
            and shots[-1].framing == "extreme"
        ):
            frame = "medium"
        # Keep the story world coherent through fragments that carry no setting.
        note = f"{LOCATION[loc]} · {ACTION[action]} · {FRAMING[frame]}"
        shots.append(Shot(text, loc, subject, action, frame, lighting, mood, note))
        prev = loc
    return shots


def storyboard(raw):
    return [asdict(s) for s in plan_shots(split_script(raw))]


THEMES = {
    "003": ("#182631", "#304351", "#7f9b8b", "#d4a064", "#efe1ba"),
    "004": ("#121a26", "#27354a", "#5d788e", "#bc5b51", "#ccdcde"),
    "022": ("#0d2022", "#294641", "#5e8a78", "#d7c88a", "#d8e3ce"),
    "025": ("#17252d", "#3b4d4d", "#939171", "#d7a65d", "#f7dcb0"),
    "086": ("#102b3b", "#305c71", "#79aeb8", "#d9d5a2", "#d8e8eb"),
}


def rgb(s):
    return (
        tuple(int(s[i : i + 2], 16) for i in (1, 3, 5))
        if isinstance(s, str)
        else tuple(s)
    )


def blend(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(rgb(a), rgb(b)))


def shade(c, k):
    return tuple(max(0, min(255, round(v * k))) for v in rgb(c))


class Canvas:
    def __init__(self, im):
        self.im = im
        self.d = ImageDraw.Draw(im)
        self.w, self.h = im.size
        self.s = min(im.size)

    def pos(self, x, y):
        return (int(x * self.w), int(y * self.h))

    def p(self, pts, fill, outline=None, width=1):
        self.d.polygon(
            [self.pos(x, y) for x, y in pts], fill=fill, outline=outline, width=width
        )

    def r(self, x1, y1, x2, y2, fill, outline=None, width=1):
        self.d.rectangle(
            (*self.pos(x1, y1), *self.pos(x2, y2)),
            fill=fill,
            outline=outline,
            width=width,
        )

    def line(self, pts, fill, width=1):
        self.d.line(
            [self.pos(x, y) for x, y in pts], fill=fill, width=width, joint="curve"
        )

    def ellipse(self, x, y, rx, ry, fill, outline=None, width=1):
        self.d.ellipse(
            (*self.pos(x - rx, y - ry), *self.pos(x + rx, y + ry)),
            fill=fill,
            outline=outline,
            width=width,
        )


def window(c, x, y, w, h, col, light):
    c.r(x, y, x + w, y + h, col, light, max(1, c.s // 160))
    c.line([(x + w / 2, y), (x + w / 2, y + h)], light, max(1, c.s // 130))
    c.line([(x, y + h * 0.46), (x + w, y + h * 0.46)], light, max(1, c.s // 130))


def tree(c, x, base, height, spread, seed, col, fol):
    rng = random.Random(seed)
    top = base - height
    tail = x + spread * 0.08
    c.p(
        [
            (x - spread * 0.065, base),
            (x - spread * 0.032, base - height * 0.52),
            (tail, top),
            (x + spread * 0.07, base - height * 0.45),
            (x + spread * 0.10, base),
        ],
        col,
    )
    for j in range(5):
        y = top + height * (0.1 + j * 0.13)
        x2 = x + (-1 if j % 2 else 1) * spread * rng.uniform(0.21, 0.48)
        c.line(
            [(x, y + height * 0.18), (x2, y)], col, max(1, int(c.s * spread * 0.028))
        )
    for j in range(13):
        a = x + rng.uniform(-spread * 0.45, spread * 0.45)
        b = top + rng.uniform(-height * 0.035, height * 0.42)
        r = spread * rng.uniform(0.14, 0.28)
        c.ellipse(a, b, r, r * c.w / c.h * 0.6, blend(fol, col, rng.random() * 0.55))


def hut(c, x, base, w, h, col, mid, light):
    y = base - h
    c.p([(x, y), (x + w * 0.72, y - h * 0.08), (x + w * 0.72, base), (x, base)], col)
    c.p(
        [
            (x + w * 0.72, y - h * 0.08),
            (x + w, y + h * 0.06),
            (x + w, base - h * 0.12),
            (x + w * 0.72, base),
        ],
        shade(col, 0.64),
    )
    c.p(
        [
            (x - w * 0.10, y),
            (x + w * 0.32, y - h * 0.55),
            (x + w * 0.86, y - h * 0.08),
            (x + w * 1.05, y + h * 0.03),
            (x + w * 0.37, y - h * 0.34),
        ],
        mid,
    )
    c.line(
        [(x - w * 0.1, y), (x + w * 0.32, y - h * 0.55), (x + w * 1.05, y + h * 0.03)],
        light,
        2,
    )
    for j in range(1, 7):
        c.line(
            [(x + j * w * 0.1, y - h * 0.015), (x + j * w * 0.1, base)],
            blend(col, mid, 0.4),
            1,
        )
    c.r(x + w * 0.14, y + h * 0.42, x + w * 0.32, base, shade(col, 0.4))
    window(c, x + w * 0.45, y + h * 0.27, w * 0.16, h * 0.22, light, shade(col, 0.75))
    for q in (x + w * 0.08, x + w * 0.63, x + w * 0.92):
        c.line([(q, base - h * 0.03), (q, base + h * 0.13)], shade(col, 0.55), 3)


def interior(c, location, bg, mid, light, accent, day):
    floor = 0.73
    van = 0.39
    c.p([(0, 0), (1, 0), (1, floor), (0, floor)], blend(bg, mid, 0.5))
    c.p([(0, 0), (0.18, 0.12), (0.18, 0.65), (0, 0.82)], shade(mid, 0.56))
    c.p([(1, 0), (0.83, 0.12), (0.83, 0.65), (1, 0.82)], shade(mid, 0.66))
    c.p([(0, 0.65), (1, 0.65), (1, 1), (0, 1)], shade(mid, 0.51))
    for x in range(14):
        c.line(
            [(0.5 + (x / 13 - 0.5) * 0.46, 0.65), (x / 13 * 1.8 - 0.4, 1)],
            blend(bg, mid, 0.55),
            1,
        )
    for y in (0.69, 0.76, 0.85, 0.96):
        c.line([(0, y), (1, y)], blend(bg, mid, 0.6), 1)
    for x in range(12):
        c.line([(x / 11, 0.10), (x / 11, 0.65)], shade(mid, 0.8), 1)
    c.r(0, 0.06, 1, 0.095, shade(mid, 0.47))
    c.r(0, 0.61, 1, 0.657, shade(mid, 0.53))
    if location == "door":
        # Solid timber door and deep jamb, warm light visible at threshold.
        c.r(0.43, 0.13, 0.86, 0.76, shade(bg, 0.6), shade(light, 0.69), 3)
        c.r(0.465, 0.155, 0.825, 0.733, shade(mid, 1.05), shade(accent, 0.58), 2)
        for j in range(7):
            x = 0.477 + j * 0.048
            c.line([(x, 0.17), (x, 0.72)], shade(bg, 0.85), 2)
            c.line([(x + 0.006, 0.18), (x + 0.006, 0.71)], shade(light, 0.68), 1)
        for y in (0.26, 0.57):
            c.r(0.47, y, 0.82, y + 0.025, shade(bg, 0.72), shade(mid, 0.8))
        c.ellipse(0.50, 0.47, 0.009, 0.006, accent, shade(bg, 0.5), 2)
        c.p(
            [(0.46, 0.74), (0.83, 0.74), (0.96, 0.87), (0.26, 0.87)],
            blend(mid, accent, 0.20),
        )
        window(c, 0.10, 0.21, 0.20, 0.23, shade(bg, 0.7), shade(light, 0.7))
        c.p([(0.12, 0.21), (0.28, 0.21), (0.33, 0.47), (0.10, 0.47)], shade(mid, 1.12))
    elif location in ("bedroom", "underbed"):
        window(c, 0.11, 0.15, 0.27, 0.28, blend(bg, light, 0.24), shade(light, 0.7))
        c.p(
            [(0.12, 0.18), (0.2, 0.18), (0.36, 0.43), (0.26, 0.43)],
            blend(mid, light, 0.36),
        )
        c.p([(0.11, 0.46), (0.63, 0.40), (0.91, 0.55), (0.33, 0.64)], shade(mid, 0.73))
        c.p(
            [(0.09, 0.50), (0.62, 0.465), (0.92, 0.61), (0.34, 0.68)],
            shade(light, 0.75),
        )
        c.p(
            [(0.11, 0.49), (0.61, 0.455), (0.90, 0.58), (0.34, 0.65)],
            blend(light, accent, 0.18),
        )
        c.p(
            [(0.13, 0.49), (0.30, 0.48), (0.41, 0.53), (0.23, 0.55)],
            shade(accent, 1.12),
        )
        c.p(
            [(0.30, 0.51), (0.63, 0.48), (0.90, 0.60), (0.34, 0.65)],
            blend(light, mid, 0.3),
        )
        for j in range(5):
            y = 0.525 + j * 0.018
            c.line(
                [(0.33, y), (0.60, y - 0.025), (0.80, y + 0.043)], shade(mid, 1.15), 1
            )
        c.p([(0.09, 0.50), (0.34, 0.66), (0.34, 0.72), (0.09, 0.58)], shade(mid, 0.78))
        c.p([(0.34, 0.66), (0.92, 0.61), (0.92, 0.67), (0.34, 0.72)], shade(bg, 0.65))
        for x, y in ((0.11, 0.58), (0.34, 0.72), (0.90, 0.67)):
            c.r(x - 0.009, y, x + 0.013, y + 0.105, shade(bg, 0.66))
    else:
        window(c, 0.10, 0.16, 0.28, 0.27, blend(bg, light, 0.2), shade(light, 0.8))
        c.p(
            [(0.12, 0.16), (0.20, 0.16), (0.39, 0.42), (0.30, 0.42)],
            blend(mid, light, 0.45),
        )
        c.p(
            [(0.42, 0.56), (0.82, 0.52), (0.95, 0.63), (0.47, 0.68)], shade(accent, 0.7)
        )
        c.p([(0.47, 0.68), (0.95, 0.63), (0.95, 0.66), (0.47, 0.71)], shade(mid, 0.6))
        for x, y in ((0.48, 0.71), (0.92, 0.66), (0.77, 0.59)):
            c.r(x - 0.009, y, x + 0.014, y + 0.10, shade(bg, 0.65))
        if location == "desk":
            c.p([(0.56, 0.555), (0.69, 0.545), (0.79, 0.58), (0.65, 0.59)], light)
            c.line([(0.625, 0.55), (0.70, 0.58)], shade(mid, 0.5), 1)
            c.r(0.79, 0.36, 0.82, 0.55, shade(bg, 0.7))
            c.p([(0.70, 0.36), (0.89, 0.36), (0.86, 0.42), (0.74, 0.42)], accent)
        elif location == "kitchen":
            c.ellipse(0.71, 0.57, 0.10, 0.047, shade(bg, 0.55), light, 2)
            c.ellipse(0.71, 0.54, 0.085, 0.025, shade(mid, 1.1), light, 2)
            c.r(0.66, 0.54, 0.76, 0.57, shade(mid, 0.68))
        else:
            c.r(0.7, 0.42, 0.75, 0.55, shade(accent, 0.7), light, 1)
            c.ellipse(0.725, 0.47, 0.018, 0.040, accent)


@lru_cache(maxsize=8)
def background(w, h, location, style, lighting):
    bg, mid, light, accent, pale = THEMES[style]
    day = lighting == "day"
    if day:
        bg, mid, light, accent, pale = (
            "#537f8b",
            "#57786f",
            "#b8c7a2",
            "#dfaa68",
            "#ffe8bd",
        )
    im = Image.new("RGB", (w, h))
    c = Canvas(im)
    top = blend(bg, mid, 0.04)
    bottom = blend(mid, light, 0.45 if day else 0.22)
    for y in range(h):
        c.d.line((0, y, w, y), fill=blend(top, bottom, (y / max(1, h - 1)) ** 0.75))
    rng = random.Random(781 + sum(map(ord, location)))
    indoors = location in ("door", "bedroom", "underbed", "room", "desk", "kitchen")
    if indoors:
        interior(c, location, bg, mid, light, accent, day)
    else:
        c.ellipse(0.78, 0.20, 0.11, 0.11 * w / h, pale)
        if not day:
            for _ in range(24):
                x, y = rng.uniform(0.06, 0.94), rng.uniform(0.05, 0.39)
                c.ellipse(x, y, 0.0018, 0.0018 * w / h, blend(pale, bg, 0.3))
        for k in range(4):
            y = 0.43 + k * 0.08
            pts = (
                [(0, 1)]
                + [(j / 15, y + rng.uniform(-0.13, 0.045)) for j in range(16)]
                + [(1, 1)]
            )
            c.p(pts, blend(light, bg, 0.25 + k * 0.18))
        c.p(
            [
                (0, 0.65),
                (0.22, 0.60),
                (0.46, 0.65),
                (0.78, 0.59),
                (1, 0.64),
                (1, 1),
                (0, 1),
            ],
            shade(mid, 0.83),
        )
        if location in ("river", "sea"):
            c.p(
                [(0, 0.59), (0.37, 0.61), (0.83, 0.59), (1, 0.62), (1, 1), (0, 1)],
                blend(mid, light, 0.45),
            )
            for j in range(50):
                y = rng.uniform(0.62, 0.97)
                x = rng.random()
                ww = rng.uniform(0.02, 0.17)
                c.line(
                    [(x, y), (min(1, x + ww), y)],
                    blend(light, pale, rng.random() * 0.4),
                    1,
                )
            c.p(
                [
                    (0, 0.69),
                    (0.17, 0.72),
                    (0.33, 0.79),
                    (0.65, 0.90),
                    (0.74, 1),
                    (0, 1),
                ],
                shade(mid, 0.68),
            )
            if location == "river":
                for x, y, l, s in [
                    (0.08, 0.72, 0.05, 0.025),
                    (0.23, 0.78, 0.04, 0.016),
                    (0.40, 0.88, 0.07, 0.03),
                ]:
                    c.ellipse(x, y, l, s, shade(light, 0.58), bg, 1)
        elif location in ("village", "market"):
            for i, (x, base, ww, hh) in enumerate(
                [
                    (0.08, 0.60, 0.31, 0.18),
                    (0.48, 0.54, 0.21, 0.13),
                    (0.60, 0.68, 0.36, 0.23),
                ]
            ):
                hut(
                    c,
                    x,
                    base,
                    ww,
                    hh,
                    shade(mid, 0.9 + i * 0.06),
                    shade(bg, 0.95),
                    accent,
                )
            c.p(
                [(0.47, 0.59), (0.56, 0.60), (0.94, 1), (0.04, 1)],
                blend(mid, light, 0.28),
            )
            if location == "market":
                c.p([(0.08, 0.44), (0.40, 0.44), (0.46, 0.53), (0.03, 0.53)], accent)
                c.r(0.09, 0.53, 0.41, 0.57, shade(mid, 0.7))
        elif location == "field":
            for j in range(9):
                c.line(
                    [(0, 0.63 + j * 0.035), (1, 0.67 + j * 0.035)],
                    blend(mid, light, 0.55),
                    2,
                )
            c.p([(0.46, 0.61), (0.53, 0.61), (0.64, 1), (0.34, 1)], shade(accent, 0.75))
        elif location == "grave":
            for x, y in [(0.18, 0.64), (0.65, 0.68), (0.82, 0.57)]:
                c.p(
                    [
                        (x - 0.05, y),
                        (x - 0.05, y - 0.09),
                        (x, y - 0.12),
                        (x + 0.05, y - 0.09),
                        (x + 0.05, y),
                    ],
                    light,
                    mid,
                    2,
                )
                c.line([(x - 0.028, y - 0.04), (x + 0.03, y - 0.04)], mid, 1)
        else:
            c.p(
                [(0.47, 0.60), (0.56, 0.60), (0.92, 1), (0.09, 1)],
                blend(mid, light, 0.28),
            )
        if location in ("forest", "road", "village", "river", "grave"):
            for i in range(9):
                x = i / 8
                tree(
                    c,
                    x,
                    0.68 + rng.uniform(-0.07, 0.08),
                    rng.uniform(0.24, 0.43),
                    rng.uniform(0.13, 0.29),
                    i + 30,
                    shade(bg, 0.88),
                    shade(mid, 0.95),
                )
        for j in range(55):
            x = rng.random()
            y = rng.uniform(0.76, 1)
            c.line(
                [(x, y), (x - rng.uniform(0.003, 0.015), y - rng.uniform(0.004, 0.02))],
                shade(bg, 0.94),
                1,
            )
    # Hand-inked paper texture, one-time per background, not frame flicker.
    grain = Image.new("RGBA", (w, h))
    g = ImageDraw.Draw(grain)
    for _ in range(int(w * h * 0.023)):
        x = rng.randrange(w)
        y = rng.randrange(h)
        g.point(
            (x, y),
            fill=(
                (230, 226, 200, rng.randint(7, 25))
                if rng.random() > 0.5
                else (4, 9, 18, rng.randint(7, 35))
            ),
        )
    im = Image.alpha_composite(im.convert("RGBA"), grain).convert("RGB")
    # Practical lighting creates local accents; cache once per scene.
    glow = Image.new("RGBA", (w, h))
    g = ImageDraw.Draw(glow)
    if indoors and location == "door":
        g.polygon(
            [
                (int(w * 0.46), int(h * 0.74)),
                (int(w * 0.83), int(h * 0.74)),
                (int(w * 0.94), int(h * 0.95)),
                (int(w * 0.18), int(h * 0.95)),
            ],
            fill=(198, 145, 72, 39),
        )
        g.line(
            (int(w * 0.47), int(h * 0.19), int(w * 0.47), int(h * 0.73)),
            fill=(233, 183, 105, 115),
            width=max(1, w // 100),
        )
    elif indoors:
        g.polygon(
            [
                (int(w * 0.10), int(h * 0.17)),
                (int(w * 0.37), int(h * 0.17)),
                (int(w * 0.92), int(h * 0.77)),
                (int(w * 0.35), int(h * 0.77)),
            ],
            fill=(151, 190, 207, 37),
        )
    elif day:
        g.ellipse(
            (int(w * 0.25), int(h * 0.0), int(w * 1.15), int(h * 0.64)),
            fill=(255, 223, 155, 45),
        )
    else:
        g.ellipse(
            (int(w * 0.59), int(h * 0.03), int(w * 0.97), int(h * 0.37)),
            fill=(222, 218, 160, 28),
        )
        if location == "village":
            g.ellipse(
                (int(w * 0.15), int(h * 0.36), int(w * 0.43), int(h * 0.74)),
                fill=(245, 171, 83, 28),
            )
    glow = glow.filter(ImageFilter.GaussianBlur(max(3, w // 20)))
    return Image.alpha_composite(im.convert("RGBA"), glow).convert("RGB")


def person(c, x, y, height, role, pose, t, face=1):
    """Articulated paper-cut person: feet y, full height in normalized y."""
    s = height * c.h / c.w
    h = height
    sign = face
    cloth = {
        "boy": "#b78352",
        "girl": "#c3997b",
        "mother": "#597d75",
        "elder": "#879d8c",
        "traveler": "#637f96",
        "shadow": "#1b2028",
    }.get(role, "#637f96")
    skin = "#e6b48e" if role != "shadow" else "#48515a"
    hair = "#20282a"
    ink = "#202a30"
    pants = shade(cloth, 0.49)
    swing = (
        math.sin(t * 12) * 0.055
        if pose == "run"
        else math.sin(t * 6) * 0.045 if pose == "walk" else 0
    )
    bob = abs(swing) * h * 0.12
    y -= bob

    def pp(ax, ay):
        return x + ax * s * sign, y + ay * h

    def poly(pts, f, ol=ink):
        c.p([pp(a, b) for a, b in pts], f, ol, 1)

    def line(pts, f, ww):
        c.line([pp(a, b) for a, b in pts], f, max(1, int(c.s * ww * h / 0.44)))

    def oval(ax, ay, rx, ry, f, ol=None):
        xx, yy = pp(ax, ay)
        c.ellipse(xx, yy, rx * s, ry * h, f, ol, 1)

    if pose == "sleep":
        # Reclining head/resting shoulders, no standing character on bed.
        c.ellipse(x - s * 0.23, y - h * 0.04, s * 0.11, h * 0.105, skin, ink, 1)
        c.ellipse(x - s * 0.26, y - h * 0.10, s * 0.10, h * 0.055, hair)
        c.line([(x - s * 0.28, y - h * 0.06), (x - s * 0.21, y - h * 0.06)], ink, 1)
        c.p(
            [
                (x - s * 0.14, y - h * 0.08),
                (x + s * 0.35, y - h * 0.065),
                (x + s * 0.46, y + h * 0.01),
                (x - s * 0.12, y + h * 0.03),
            ],
            cloth,
            ink,
            1,
        )
        c.line([(x - s * 0.07, y - h * 0.03), (x + s * 0.43, y)], shade(cloth, 1.25), 2)
        return
    # Feet and legs, jointed arm poses.
    oval(0, -0.005, 0.17, 0.022, shade("#111923", 0.85))
    poly(
        [
            (-0.105, -0.42),
            (-0.025, -0.42),
            (-0.025 + swing, -0.12),
            (-0.07 + swing, -0.025),
            (-0.135 + swing, -0.025),
            (-0.13, -0.16),
        ],
        pants,
    )
    poly(
        [
            (0.025, -0.42),
            (0.12, -0.42),
            (0.13, -0.16),
            (0.14 - swing, -0.025),
            (0.08 - swing, -0.025),
            (0.01 - swing, -0.15),
        ],
        shade(pants, 0.83),
    )
    oval(-0.105 + swing, -0.015, 0.066, 0.028, ink)
    oval(0.12 - swing, -0.015, 0.065, 0.026, ink)
    poly(
        [
            (-0.15, -0.71),
            (-0.10, -0.77),
            (0.105, -0.77),
            (0.155, -0.70),
            (0.12, -0.38),
            (-0.12, -0.38),
        ],
        cloth,
    )
    poly(
        [(-0.10, -0.75), (0, -0.68), (0.09, -0.75), (0.03, -0.40), (-0.10, -0.40)],
        shade(cloth, 1.14),
        None,
    )
    poly(
        [(0.09, -0.75), (0.15, -0.71), (0.12, -0.38), (0.03, -0.40)],
        shade(cloth, 0.72),
        None,
    )
    line([(-0.09, -0.69), (-0.045, -0.47)], shade(cloth, 1.27), 0.003)
    line([(-0.07, -0.45), (-0.03, -0.44)], shade(cloth, 0.65), 0.003)
    line([(-0.10, -0.44), (0.105, -0.44)], shade(cloth, 0.58), 0.004)
    if pose in ("reach", "knock", "light", "hold", "work"):
        line([(0.12, -0.68), (0.24, -0.60), (0.34, -0.68)], shade(cloth, 0.76), 0.026)
        oval(0.34, -0.68, 0.037, 0.039, skin, ink)
        line([(-0.12, -0.68), (-0.16, -0.48), (-0.04, -0.50)], cloth, 0.024)
        oval(-0.04, -0.50, 0.035, 0.03, skin)
    elif pose in ("listen", "look", "pause"):
        line([(0.12, -0.68), (0.17, -0.53), (0.07, -0.77)], shade(cloth, 0.82), 0.026)
        oval(0.07, -0.77, 0.036, 0.034, skin, ink)
        line(
            [(-0.13, -0.67), (-0.20, -0.48), (-0.15, -0.43)], shade(cloth, 0.80), 0.025
        )
        oval(-0.15, -0.43, 0.034, 0.036, skin, ink)
    elif pose in ("walk", "run"):
        line(
            [(0.12, -0.68), (0.23 + swing, -0.56), (0.19 + swing, -0.46)],
            shade(cloth, 0.8),
            0.022,
        )
        oval(0.19 + swing, -0.46, 0.036, 0.032, skin)
        line(
            [(-0.12, -0.68), (-0.23 - swing, -0.56), (-0.16 - swing, -0.45)],
            shade(cloth, 0.85),
            0.022,
        )
        oval(-0.16 - swing, -0.45, 0.035, 0.033, skin)
    else:
        line([(0.12, -0.69), (0.17, -0.53), (0.15, -0.43)], shade(cloth, 0.80), 0.026)
        oval(0.15, -0.43, 0.035, 0.034, skin, ink)
        line(
            [(-0.12, -0.69), (-0.17, -0.54), (-0.15, -0.43)], shade(cloth, 0.73), 0.025
        )
        oval(-0.15, -0.43, 0.035, 0.035, skin, ink)
    poly([(-0.05, -0.77), (-0.04, -0.83), (0.055, -0.83), (0.059, -0.77)], skin)
    oval(0, -0.88, 0.105, 0.122, skin, ink)
    oval(-0.097, -0.88, 0.026, 0.038, shade(skin, 0.83), ink)
    poly(
        [
            (0.055, -0.98),
            (0.10, -0.925),
            (0.103, -0.85),
            (0.055, -0.79),
            (0.025, -0.79),
            (0.065, -0.85),
        ],
        shade(skin, 0.86),
        None,
    )
    poly(
        [
            (-0.11, -0.90),
            (-0.09, -0.98),
            (-0.04, -1.015),
            (0.045, -1.01),
            (0.103, -0.97),
            (0.112, -0.925),
            (0.035, -0.946),
            (-0.047, -0.92),
            (-0.078, -0.875),
        ],
        hair,
    )
    if role in ("mother", "girl"):
        oval(-0.088, -0.947, 0.062, 0.07, hair)
    if role == "elder":
        line([(-0.07, -0.952), (0, -0.979), (0.06, -0.955)], "#afc0b4", 0.006)
        poly(
            [
                (-0.05, -0.846),
                (0.04, -0.846),
                (0.06, -0.814),
                (0.007, -0.765),
                (-0.04, -0.81),
            ],
            "#b5c1b5",
            None,
        )
    # Expression: eyes, brows, nose and mouth, avoiding detailed likeness.
    if role != "shadow":
        oval(0.033, -0.901, 0.024, 0.019, shade(ink, 0.26))
        oval(-0.031, -0.901, 0.024, 0.019, shade(ink, 0.26))
        line([(-0.047, -0.922), (-0.017, -0.927)], hair, 0.003)
        line([(0.019, -0.926), (0.049, -0.921)], hair, 0.003)
        line(
            [(0.04, -0.893), (0.051, -0.866), (0.034, -0.861)], shade(skin, 0.65), 0.002
        )
        if pose in ("listen", "look", "run"):
            oval(0.018, -0.840, 0.016, 0.018, shade(skin, 0.5))
        else:
            line([(-0.008, -0.843), (0.038, -0.841)], shade(skin, 0.55), 0.002)
    else:
        oval(0.035, -0.9, 0.013, 0.012, "#d96658")
        oval(-0.03, -0.9, 0.013, 0.012, "#d96658")


def animal(c, x, y, t):
    # A small deer in a woodland shot, stylized original animal.
    c.ellipse(x, y - 0.08, 0.09, 0.035, "#a97755", "#3a3833", 2)
    c.ellipse(x + 0.095, y - 0.125, 0.037, 0.034, "#bc9068", "#3a3833", 1)
    for dx in (-0.055, -0.02, 0.045, 0.075):
        c.line(
            [(x + dx, y - 0.065), (x + dx + 0.012 * math.sin(t * 4 + dx * 20), y)],
            "#594330",
            3,
        )
    c.p([(x + 0.09, y - 0.15), (x + 0.08, y - 0.19), (x + 0.11, y - 0.16)], "#7d583e")
    c.p([(x + 0.11, y - 0.15), (x + 0.14, y - 0.19), (x + 0.14, y - 0.145)], "#7d583e")
    c.ellipse(x + 0.108, y - 0.126, 0.006, 0.004, "#18252a")


@lru_cache(maxsize=4)
def vignette(w, h):
    mask = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(mask)
    d.ellipse((-w * 0.2, -h * 0.12, w * 1.2, h * 1.12), fill=255)
    return mask.filter(ImageFilter.GaussianBlur(max(10, min(w, h) // 6)))


def render_frame(w, h, shot, style, t, progress, effects=DEFAULT):
    if effects.art == "painted":
        painted = painted_frame(w, h, shot, t, progress)
        if painted is not None:
            # Catalog adapters remain meaningful as a base art grade. The director
            # sliders then operate on the same actual pixels.
            scale = {
                "003": (1.05, 1.01, 0.94),
                "004": (0.87, 0.98, 1.08),
                "022": (0.92, 1.04, 0.96),
                "025": (1.0, 1.0, 1.0),
                "086": (0.90, 1.03, 1.12),
            }[style]
            if scale != (1.0, 1.0, 1.0):
                painted = painted.point(
                    [min(255, round(x * v)) for v in scale for x in range(256)]
                )
            picture = camera_frame(
                painted, shot.framing, shot.location, shot.subject, progress, effects
            )
            return apply_effects(picture, effects, t, shot.lighting == "night")
    im = background(w, h, shot.location, style, shot.lighting).copy()
    c = Canvas(im)
    bg, mid, light, accent, pale = THEMES[style]
    indoor = shot.location in ("door", "bedroom", "underbed", "room", "desk", "kitchen")
    u = max(0, min(1, progress))
    ease = u * u * (3 - 2 * u)
    action = shot.action
    role = shot.subject
    if shot.location == "underbed":
        c.r(0, 0.70, 1, 1, shade(bg, 0.38))
        c.p([(0, 0.32), (1, 0.28), (1, 0.51), (0, 0.62)], shade(mid, 0.6))
        c.p([(0, 0.51), (1, 0.44), (1, 0.58), (0, 0.65)], shade(bg, 0.52))
        c.r(0.08, 0.46, 0.15, 0.85, shade(bg, 0.45))
        c.r(0.87, 0.44, 0.93, 0.82, shade(bg, 0.45))
        # Sliver of a face emerges as the camera approaches floor level.
        y = 0.72 - 0.055 * ease
        c.ellipse(0.57, y, 0.17, 0.11, shade(bg, 0.61))
        c.p(
            [
                (0.43, y - 0.04),
                (0.50, y - 0.11),
                (0.64, y - 0.10),
                (0.72, y - 0.035),
                (0.67, y + 0.03),
                (0.49, y + 0.04),
            ],
            shade(light, 0.42),
        )
        eye = "#bf514c"
        c.ellipse(0.53, y, 0.018, 0.010, eye if math.sin(t * 2) > -0.98 else bg)
        c.ellipse(0.64, y, 0.018, 0.010, eye)
        c.ellipse(0.53, y, 0.006, 0.008, bg)
        c.ellipse(0.64, y, 0.006, 0.008, bg)
        c.line([(0.57, y + 0.045), (0.61, y + 0.041)], shade(bg, 0.4), 2)
        c.p([(0, 0.91), (0.16, 0.80), (0.28, 0.88), (0.36, 1), (0, 1)], shade(bg, 0.3))
    elif action == "sleep":
        person(c, 0.49, 0.542, 0.35, role, "sleep", t)
        person(c, 0.15, 0.86, 0.32, "boy", "look", t)
    elif role == "door":
        if action == "knock":
            # Close detail of an ambiguous hand beside the timber rather than fake camera shake.
            dx = 0.025 * math.sin(t * 12) * (1 if u < 0.8 else 0.1)
            c.p(
                [
                    (0.90, 0.48),
                    (0.71 + dx, 0.42),
                    (0.65 + dx, 0.46),
                    (0.68 + dx, 0.51),
                    (0.89, 0.59),
                ],
                shade(mid, 0.72),
                bg,
                2,
            )
            c.ellipse(0.67 + dx, 0.47, 0.042, 0.027, "#9a745e", shade(bg, 0.6), 2)
            if math.sin(t * 12) > 0.63:
                c.line([(0.63, 0.44), (0.62, 0.425)], accent, 2)
                c.line([(0.61, 0.49), (0.59, 0.49)], accent, 1)
        else:
            c.p(
                [(0.44, 0.74), (0.81, 0.74), (0.86, 0.84), (0.31, 0.84)],
                shade(bg, 0.47),
            )
    elif role == "shadow":
        person(c, 0.60, 0.75, 0.48, "shadow", "pause", t)
        if shot.mood == "horror":
            person(c, 0.21, 0.88, 0.43, "boy", "look", t)
    elif role == "animal":
        animal(c, 0.68, 0.76, t)
        person(c, 0.26, 0.88, 0.43, "girl", "look", t)
    elif role != "environment":
        height = 0.48 if indoor else 0.38
        x = 0.23 if shot.location == "door" else 0.50
        y = 0.85 if indoor else 0.83
        if action == "walk":
            x = 0.23 + 0.34 * ease
            y = 0.87 - 0.08 * ease
            height = 0.40 - 0.08 * ease
        elif action == "run":
            x = 0.60 - 0.38 * ease
            height = 0.43
        elif shot.framing in ("close", "extreme"):
            height = 0.60
            x = 0.40
            y = 0.91
        elif shot.framing == "over":
            height = 0.44
            x = 0.29
            y = 0.89
        person(c, x, y, height, role, action, t)
        if action == "hold":
            c.line(
                [(x + 0.06, y - height * 0.65), (x + 0.15, y - height * 0.82)],
                "#9cae7f",
                3,
            )
            for j in range(4):
                c.ellipse(
                    x + 0.13 + j * 0.01,
                    y - height * 0.79 + j * 0.013,
                    0.017,
                    0.011,
                    "#a3bd83",
                    "#4c694c",
                )
        elif action == "light":
            c.ellipse(x + 0.20, y - height * 0.65, 0.025, 0.035, "#ffe2a3")
            c.ellipse(x + 0.20, y - height * 0.64, 0.009, 0.025, "#e6a64b")
    elif shot.location == "village":
        person(c, 0.43, 0.78, 0.25, "elder", "walk", t)
    # Motivated light/fog, stable particles. No title, scene counter or HUD.
    if not indoor:
        rng = random.Random(358)
        for i in range(24):
            xx = (rng.random() + t * (0.018 + i * 0.001)) % 1
            yy = (rng.random() + t * 0.01) % 1
            if style in ("004", "022") and shot.lighting == "night":
                c.line([(xx, yy), (xx - 0.012, yy + 0.024)], blend(light, bg, 0.40), 1)
            elif i % 2 == 0:
                c.ellipse(xx, yy, 0.0025, 0.0015, blend(pale, mid, 0.45))
    if shot.location in ("village", "forest", "road", "grave"):
        # Foreground framing enhances parallax and depth; edges, not the subject.
        c.p(
            [(0, 0.15), (0.036, 0.34), (0.025, 0.67), (0.09, 0.88), (0.14, 1), (0, 1)],
            shade(bg, 0.56),
        )
        c.p(
            [(1, 0.18), (0.97, 0.44), (0.985, 0.7), (0.90, 0.93), (0.87, 1), (1, 1)],
            shade(bg, 0.52),
        )
        for j in range(5):
            c.line(
                [(0, 0.78 + j * 0.04), (0.10 + j * 0.01, 0.72 + j * 0.04)],
                shade(bg, 0.62),
                2,
            )
    # Same director choices apply to procedural fallback shots as painted plates.
    picture = camera_frame(
        im, shot.framing, shot.location, shot.subject, progress, effects
    )
    return apply_effects(picture, effects, t, shot.lighting == "night")
