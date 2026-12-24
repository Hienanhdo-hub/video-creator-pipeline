"""Single-worker private queue with durable state, cancellation and validated output."""

import json
import os
import queue
import re
import shutil
import signal
import subprocess
import threading
import time
import uuid
from pathlib import Path
from studio_options import dimensions
from .models import JobSettings
from .runtime import ROOT
from lite_render import LITE_STYLES, MAX_SECONDS, MAX_WORDS, split_script
from director_effects import DirectorEffects

TERMINAL = {"complete", "failed", "cancelled"}
ID = re.compile(r"^[0-9a-f]{32}$")


class QueueFull(RuntimeError):
    pass


class JobManager:
    def __init__(self, runtime):
        self.runtime = runtime
        self.root = runtime.work
        self.lock = threading.RLock()
        self.q = queue.Queue()
        self.states = {}
        self.processes = {}
        self.worker = None
        self.stop = threading.Event()
        self._load()

    def _load(self):
        for path in self.root.iterdir():
            if not path.is_dir() or not ID.fullmatch(path.name):
                continue
            try:
                state = json.loads((path / "state.json").read_text())
            except (OSError, ValueError):
                continue
            if state.get("id") != path.name:
                continue
            if state.get("status") == "running" or state.get("status") == "cancelling":
                state.update(
                    status="failed",
                    error="Worker đã khởi động lại. Hãy tạo job mới hoặc dùng CLI để resume.",
                    phase="failed",
                )
            elif state.get("status") == "queued":
                self.q.put(path.name)
            self.states[path.name] = state
            self._write(state)

    def start(self):
        if not self.worker or not self.worker.is_alive():
            self.worker = threading.Thread(
                target=self._loop, daemon=True, name="render-queue"
            )
            self.worker.start()

    def shutdown(self):
        self.stop.set()
        with self.lock:
            for job in list(self.processes):
                self.cancel(job)

    def _job_dir(self, job_id):
        if not ID.fullmatch(job_id):
            raise KeyError(job_id)
        return self.root / job_id

    def _write(self, state):
        path = self._job_dir(state["id"]) / "state.json"
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2))
        os.replace(tmp, path)

    def _set(self, job_id, **kwargs):
        with self.lock:
            s = self.states[job_id]
            # A cancellation request must not be overwritten by late subprocess progress.
            if s["status"] in {"cancelling", "cancelled"} and kwargs.get(
                "status"
            ) not in (
                "cancelled",
                "failed",
            ):
                return
            s.update(**kwargs, updated_at=time.time())
            self._write(s)

    def list(self):
        with self.lock:
            return sorted(
                [self._public(x) for x in self.states.values()],
                key=lambda x: x["created_at"],
                reverse=True,
            )

    def get(self, job_id):
        with self.lock:
            if job_id not in self.states:
                raise KeyError(job_id)
            return self._public(self.states[job_id])

    def _public(self, s):
        out = {
            k: s[k]
            for k in (
                "id",
                "title",
                "status",
                "phase",
                "progress",
                "detail",
                "created_at",
                "updated_at",
                "error",
            )
            if k in s
        }
        out["settings"] = JobSettings.model_validate(s["settings"]).public()
        if s.get("qa"):
            out["qa"] = dict(s["qa"])
        return out

    def submit(self, settings, script, reference=None, extension=None):
        if not self.runtime.ready:
            raise RuntimeError(
                "Worker chưa sẵn sàng. Chạy bootstrap.sh và kiểm tra Blender/FFmpeg/Chrome."
            )
        if self.runtime.lite:
            if reference is not None or settings.voice_provider not in {
                "piper",
                "silent",
            }:
                raise ValueError(
                    "Worker Lite chỉ hỗ trợ Piper hoặc bản nháp không âm thanh."
                )
            if (
                settings.resolution != "720p"
                or settings.fps != 24
                or settings.quality != "draft"
            ):
                raise ValueError("Worker Lite chỉ hỗ trợ 720p, 24fps, Draft.")
            if settings.duration is not None and settings.duration > MAX_SECONDS:
                raise ValueError("Worker Lite tối đa 30 giây.")
            if settings.style not in LITE_STYLES | {"auto"}:
                raise ValueError("Mẫu này chỉ có trong Full Worker.")
            try:
                split_script(script)
            except ValueError:
                raise ValueError("Worker Lite cần 1–90 từ lời đọc.") from None
        elif settings.effects != DirectorEffects():
            raise ValueError("Bàn chỉnh phim hiện chỉ hỗ trợ Worker Lite.")
        elif settings.voice_provider in {"piper", "silent"}:
            raise ValueError(
                "Piper và bản nháp không âm thanh chỉ được bật trên worker Lite."
            )
        if settings.voice_provider == "elevenlabs" and not self.runtime.eleven_enabled:
            raise RuntimeError("ElevenLabs chưa được bật và cấu hình ở worker.")
        if settings.voice_provider == "voice_studio" and reference is None:
            raise ValueError("Hãy tải file giọng mẫu.")
        if settings.voice_provider != "voice_studio" and reference is not None:
            raise ValueError("Chỉ Voice Studio nhận file giọng mẫu.")
        if (
            not script.strip()
            or len(script.encode("utf-8")) > self.runtime.max_script_bytes
            or len(script.split()) > 4000
        ):
            raise ValueError("Kịch bản trống hoặc quá dài.")
        with self.lock:
            # Free storage is ephemeral and bounded. Remove expired private jobs,
            # then oldest terminal results if more than five remain.
            if self.runtime.lite:
                done = sorted(
                    (s for s in self.states.values() if s["status"] in TERMINAL),
                    key=lambda s: s["updated_at"],
                )
                for i, state in enumerate(done):
                    if state["updated_at"] < time.time() - 86400 or i < len(done) - 4:
                        self.delete(state["id"])
            active = sum(s["status"] not in TERMINAL for s in self.states.values())
            if active >= self.runtime.max_queue:
                raise QueueFull("Hàng đợi đã đầy. Chờ job đang chạy hoặc huỷ một job.")
            job_id = uuid.uuid4().hex
            path = self._job_dir(job_id)
            path.mkdir(mode=0o700)
            try:
                (path / "script.txt").write_text(script, encoding="utf-8")
                if reference is not None:
                    if extension not in {
                        ".wav",
                        ".mp3",
                        ".m4a",
                        ".ogg",
                        ".webm",
                        ".oga",
                        ".opus",
                    }:
                        raise ValueError("Định dạng audio không hỗ trợ.")
                    refpath = path / ("reference" + extension)
                    with refpath.open("wb") as dst:
                        shutil.copyfileobj(reference, dst, length=1024 * 1024)
                    if refpath.stat().st_size > self.runtime.max_voice_bytes:
                        raise ValueError("File audio vượt 30 MB.")
                    # No execution of uploaded bytes; ffprobe only inspects the supplied local audio.
                    r = subprocess.run(
                        [
                            "ffprobe",
                            "-v",
                            "error",
                            "-show_entries",
                            "format=duration:stream=codec_type",
                            "-of",
                            "json",
                            str(refpath),
                        ],
                        capture_output=True,
                        text=True,
                        timeout=20,
                        check=False,
                    )
                    try:
                        d = json.loads(r.stdout)
                        duration = float(d["format"]["duration"])
                        if (
                            r.returncode
                            or not 10 <= duration <= 180
                            or not any(
                                i.get("codec_type") == "audio" for i in d["streams"]
                            )
                        ):
                            raise ValueError
                    except (ValueError, KeyError, TypeError):
                        raise ValueError(
                            "Audio phải đọc được, có tiếng và dài 10–180 giây."
                        ) from None
                now = time.time()
                state = {
                    "id": job_id,
                    "title": settings.title,
                    "settings": settings.model_dump(),
                    "status": "queued",
                    "phase": "queued",
                    "progress": 0,
                    "detail": "Đang chờ worker",
                    "created_at": now,
                    "updated_at": now,
                }
                self.states[job_id] = state
                self._write(state)
                self.q.put(job_id)
                return self._public(state)
            except Exception:
                shutil.rmtree(path, ignore_errors=True)
                self.states.pop(job_id, None)
                raise

    def command(self, job_id, settings):
        p = self._job_dir(job_id)
        if self.runtime.lite:
            a = [
                "--script",
                p / "script.txt",
                "--out",
                p / "output.mp4",
                "--work",
                p / "render",
                "--model",
                self.runtime.piper_model,
                "--title",
                settings.title,
                "--ratio",
                settings.ratio,
                "--style",
                settings.style,
                "--music",
                settings.music,
                "--background-level",
                settings.background_level,
                "--effects-json",
                settings.effects.model_dump_json(),
            ]
            if settings.voice_provider == "silent":
                a += ["--visual-only"]
            if settings.duration is not None:
                a += ["--duration", settings.duration]
            if not settings.captions:
                a += ["--no-captions"]
            if not settings.sound_effects:
                a += ["--no-sfx"]
            return list(
                map(str, [self.runtime.python, "-u", ROOT / "lite_render.py", *a])
            )
        a = [
            "--script",
            p / "script.txt",
            "--out",
            p / "output.mp4",
            "--work",
            p / "render",
            "--lumreels",
            self.runtime.lumreels,
            "--chrome",
            self.runtime.chrome,
            "--title",
            settings.title,
            "--ratio",
            settings.ratio,
            "--resolution",
            settings.resolution,
            "--fps",
            settings.fps,
            "--quality",
            settings.quality,
            "--style",
            settings.style,
            "--voice",
            settings.voice,
            "--music",
            settings.music,
            "--background-level",
            settings.background_level,
        ]
        if settings.duration is not None:
            a += ["--duration", settings.duration]
        if not settings.captions:
            a += ["--no-captions"]
        if not settings.sound_effects:
            a += ["--no-sfx"]
        if settings.voice_provider == "voice_studio":
            ref = next(p.glob("reference.*"), None)
            if ref is None or not settings.voice_consent:
                raise ValueError("Missing authorized voice reference")
            a += ["--engine", "vieneu", "--voice-ref", ref, "--consent"]
        elif settings.voice_provider == "elevenlabs":
            if not self.runtime.eleven_enabled or not settings.external_voice_approved:
                raise RuntimeError("ElevenLabs provider was not approved/enabled")
            a += [
                "--engine",
                "elevenlabs",
                "--eleven-voice-id",
                settings.eleven_voice_id,
                "--eleven-model",
                settings.eleven_model,
                "--allow-external-voice",
            ]
        else:
            a += ["--engine", "vieneu"]
        return list(map(str, [self.runtime.python, "-u", ROOT / "studio.py", *a]))

    def _env(self, settings):
        env = dict(os.environ)
        env.update(
            {
                "HF_HOME": str(self.runtime.root / "models"),
                "HF_HUB_OFFLINE": "1",
                "HF_HUB_DISABLE_TELEMETRY": "1",
                "HYPERFRAMES_NO_TELEMETRY": "1",
                "DO_NOT_TRACK": "1",
                "OPENBLAS_NUM_THREADS": "1",
                "OMP_NUM_THREADS": "1" if self.runtime.lite else "4",
            }
        )
        # Don't pass the external API key to jobs using only local voices.
        if settings.voice_provider != "elevenlabs":
            env.pop("ELEVENLABS_API_KEY", None)
        env.pop("STUDIO_WORKER_TOKEN", None)
        return env

    def _loop(self):
        while not self.stop.is_set():
            try:
                job = self.q.get(timeout=0.2)
            except queue.Empty:
                continue
            try:
                with self.lock:
                    s = self.states.get(job)
                    if not s or s["status"] != "queued":
                        continue
                    settings = JobSettings.model_validate(s["settings"])
                self._run(job, settings)
            except Exception:
                self._set(
                    job,
                    status="failed",
                    phase="failed",
                    error="Worker gặp lỗi. Kiểm tra log cục bộ rồi thử lại.",
                    detail="Không hoàn tất",
                )
            finally:
                self.q.task_done()

    def _run(self, job, settings):
        q = self._job_dir(job)
        self._set(
            job,
            status="running",
            phase="voice",
            progress=3,
            detail="Đang khởi động worker",
        )
        proc = subprocess.Popen(
            self.command(job, settings),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            cwd=str(ROOT),
            env=self._env(settings),
            encoding="utf-8",
            errors="replace",
            start_new_session=True,
            bufsize=1,
        )
        with self.lock:
            self.processes[job] = proc
            if self.states[job]["status"] == "cancelling":
                self._terminate(proc)
        deadline = (
            threading.Timer(540, self._terminate, args=(proc,))
            if self.runtime.lite
            else None
        )
        if deadline:
            deadline.daemon = True
            deadline.start()
        err_hint = None
        chapter_base = 42.0
        chapter_span = 0.0
        with (q / "render.log").open("w", encoding="utf-8") as f:
            for line in proc.stdout:
                f.write(line)
                f.flush()
                if line.startswith("STUDIO_PROGRESS "):
                    try:
                        z = json.loads(line[len("STUDIO_PROGRESS ") :])
                        pct = float(z["percent"])
                        phase = z["phase"]
                        if phase == "render":
                            chapter_base = pct
                            m = re.search(r"(\d+)/(\d+)", z.get("detail", ""))
                            chapter_span = 47 / max(1, int(m[2])) if m else 0
                        with self.lock:
                            pct = max(self.states[job]["progress"], min(99, pct))
                        self._set(
                            job,
                            phase=phase,
                            progress=pct,
                            detail=str(z.get("detail", ""))[:160],
                        )
                    except (ValueError, KeyError, TypeError):
                        pass
                elif m := re.search(r"render (\d+)%", line):
                    with self.lock:
                        pct = max(
                            self.states[job]["progress"],
                            min(89, chapter_base + chapter_span * int(m[1]) / 100),
                        )
                    self._set(
                        job,
                        phase="render",
                        progress=pct,
                        detail="Đang render các khung hình",
                    )
                # Only controlled, non-sensitive diagnostic strings leave private logs.
                if "ElevenLabs request failed" in line:
                    err_hint = (
                        "ElevenLabs báo lỗi. Kiểm tra credits, model và quyền giọng."
                    )
                elif "Lời đọc quá dài" in line:
                    err_hint = "Lời đọc quá dài; hãy giảm số từ hoặc tăng thời lượng (tối đa 30 giây)."
                elif "Voice-reference consent required" in line:
                    err_hint = "Thiếu xác nhận quyền sử dụng giọng."
                elif "Không thể" in line and "Chrome" in line:
                    err_hint = "Chrome không khởi động được."
        rc = proc.wait()
        if deadline:
            deadline.cancel()
        with self.lock:
            self.processes.pop(job, None)
            if self.states[job]["status"] in {"cancelling", "cancelled"}:
                self._set(
                    job,
                    status="cancelled",
                    phase="cancelled",
                    detail="Đã huỷ",
                    error=None,
                )
                return
        qa_path = q / "render" / "qa.json"
        out = q / "output.mp4"
        if (
            rc != 0
            or not qa_path.exists()
            or not out.is_file()
            or out.stat().st_size < 1000
        ):
            self._set(
                job,
                status="failed",
                phase="failed",
                error=err_hint or f"Render dừng (mã {rc}). Xem log riêng trên worker.",
                detail="Không hoàn tất",
            )
            return
        qa = json.loads(qa_path.read_text())
        w, h = dimensions(settings.ratio, settings.resolution)
        if (
            qa.get("width") != w
            or qa.get("height") != h
            or qa.get("fps") != settings.fps
        ):
            self._set(
                job,
                status="failed",
                phase="failed",
                error="Kích thước/FPS không đạt yêu cầu.",
            )
            return
        if self.runtime.lite:
            (q / "script.txt").unlink(missing_ok=True)
        self._set(
            job,
            status="complete",
            phase="complete",
            progress=100,
            detail="Video đã được kiểm tra",
            qa=qa,
            error=None,
        )

    @staticmethod
    def _terminate(proc):
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            return

        def force_after_timeout():
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass

        threading.Thread(target=force_after_timeout, daemon=True).start()

    def cancel(self, job_id):
        with self.lock:
            s = self.states[job_id]
            if s["status"] in TERMINAL:
                return self._public(s)
            if s["status"] == "queued":
                self._set(
                    job_id, status="cancelled", phase="cancelled", detail="Đã huỷ"
                )
            else:
                self._set(
                    job_id,
                    status="cancelling",
                    phase="cancelling",
                    detail="Đang dừng tiến trình",
                )
                proc = self.processes.get(job_id)
                if proc:
                    self._terminate(proc)
            return self._public(self.states[job_id])

    def delete(self, job_id):
        with self.lock:
            s = self.states[job_id]
            if s["status"] not in TERMINAL:
                raise ValueError("Huỷ job trước khi xoá.")
            shutil.rmtree(self._job_dir(job_id))
            self.states.pop(job_id)

    def artifact(self, job_id, kind):
        with self.lock:
            s = self.states[job_id]
            if s["status"] != "complete":
                raise ValueError("Video chưa hoàn tất.")
            p = self._job_dir(job_id) / (
                "output.mp4" if kind == "video" else "render/captions.srt"
            )
            if not p.is_file():
                raise KeyError("artifact")
            return p, s["title"]
