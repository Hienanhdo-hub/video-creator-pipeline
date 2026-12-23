"""Runtime and security settings for the private render worker."""

import os
import secrets
import shutil
from dataclasses import dataclass
from pathlib import Path
from studio_options import PROFILES, RATIOS, RESOLUTIONS, FPS_OPTIONS

ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Runtime:
    root: Path
    work: Path
    lumreels: Path
    chrome: Path
    python: Path
    token: str
    origins: tuple[str, ...]
    max_queue: int
    max_voice_bytes: int = 30 * 1024 * 1024
    max_script_bytes: int = 200_000
    profile: str = "full"

    @property
    def lite(self):
        return self.profile == "lite"

    @property
    def piper_model(self):
        return self.root / "lite" / "vi_VN-vais1000-medium.onnx"

    @property
    def ready(self):
        if self.lite:
            return (
                self.piper_model.is_file()
                and Path(str(self.piper_model) + ".json").is_file()
                and self.python.is_file()
                and all(shutil.which(x) for x in ("ffmpeg", "ffprobe"))
            )
        return (
            (self.lumreels / "engine" / "render.mjs").is_file()
            and self.chrome.is_file()
            and self.python.is_file()
            and all(shutil.which(x) for x in ("node", "ffmpeg", "ffprobe", "blender"))
        )

    @property
    def eleven_enabled(self):
        return (
            not self.lite
            and os.getenv("STUDIO_ENABLE_ELEVENLABS") == "1"
            and bool(os.getenv("ELEVENLABS_API_KEY"))
        )


def get_runtime():
    profile = os.getenv("STUDIO_PROFILE", "full")
    if profile not in {"full", "lite"}:
        raise RuntimeError("Invalid STUDIO_PROFILE")
    root = Path(os.getenv("STUDIO_RUNTIME_ROOT", str(ROOT / ".runtime"))).resolve()
    work = Path(os.getenv("STUDIO_JOBS_DIR", str(ROOT / "jobs" / "web"))).resolve()
    work.mkdir(parents=True, exist_ok=True, mode=0o700)
    work.chmod(0o700)
    token = os.getenv("STUDIO_WORKER_TOKEN")
    token_file = work / "worker.token"
    if not token:
        if token_file.exists():
            token = token_file.read_text().strip()
        else:
            token = secrets.token_urlsafe(32)
            fd = os.open(token_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w") as f:
                f.write(token)
    if len(token) < 24:
        raise RuntimeError("Worker token needs at least 24 characters")
    chrome_value = os.getenv("STUDIO_CHROME")
    chrome = (
        Path(chrome_value).resolve()
        if chrome_value
        else next(
            (
                p
                for p in (root / "chrome").rglob("chrome-headless-shell")
                if p.is_file()
            ),
            root / "missing-chrome",
        )
    )
    py = Path(
        os.getenv(
            "STUDIO_PYTHON",
            str(
                root
                / ("lite-venv" if profile == "lite" else "voice")
                / "bin"
                / "python"
            ),
        )
    ).absolute()
    lum = Path(os.getenv("STUDIO_LUMREELS", str(root / "lumreels"))).resolve()
    origins = tuple(
        x.strip().rstrip("/")
        for x in os.getenv("STUDIO_ALLOWED_ORIGINS", "").split(",")
        if x.strip()
    )
    if "*" in origins:
        raise RuntimeError("Wildcard CORS is not allowed")
    return Runtime(
        root,
        work,
        lum,
        chrome,
        py,
        token,
        origins,
        (
            1
            if profile == "lite"
            else max(1, min(20, int(os.getenv("STUDIO_MAX_QUEUE", "5"))))
        ),
        max_voice_bytes=0 if profile == "lite" else 30 * 1024 * 1024,
        max_script_bytes=5000 if profile == "lite" else 200_000,
        profile=profile,
    )
