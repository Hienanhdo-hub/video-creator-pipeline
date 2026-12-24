"""FastAPI worker and same-origin Vercel-compatible static studio."""

import base64
import contextlib
import io
import json
import os
import re
import secrets
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request, Depends
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import UploadFile
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool
from .runtime import get_runtime, ROOT
from .models import JobSettings
from .manager import JobManager, QueueFull
from studio_options import PROFILES, RATIOS, dimensions, style_data
from lite_render import LITE_STYLES, MAX_SECONDS, MAX_WORDS
from story_lite import plan_shots, split_script, render_frame
from director_effects import DirectorEffects, NEUTRAL, draw_caption, transition_frame
from painted_story import ASSETS
from dataclasses import asdict

PUBLIC = ROOT / "web" / "public"
SUPPORTED_AUDIO = {".wav", ".mp3", ".m4a", ".ogg", ".webm", ".oga", ".opus"}


def create_app(runtime=None):
    runtime = runtime or get_runtime()
    manager = JobManager(runtime)

    @contextlib.asynccontextmanager
    async def lifespan(app):
        manager.start()
        yield
        manager.shutdown()

    app = FastAPI(
        title="Lumina Studio Worker",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    if runtime.origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=list(runtime.origins),
            allow_credentials=False,
            allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
            allow_headers=[
                "Authorization",
                "Content-Type",
                "Access-Control-Request-Private-Network",
            ],
        )

    @app.middleware("http")
    async def private_access(request, call_next):
        # Local/private network permission only for a configured exact trusted origin.
        origin = request.headers.get("origin", "").rstrip("/")
        response = await call_next(request)
        if (
            origin in runtime.origins
            and request.method == "OPTIONS"
            and request.headers.get("access-control-request-private-network") == "true"
        ):
            response.headers["Access-Control-Allow-Private-Network"] = "true"
        if request.url.path.startswith("/api"):
            response.headers["Cache-Control"] = "no-store"
            response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    def authorized(request: Request):
        header = request.headers.get("authorization", "")
        if not header.startswith("Bearer ") or not secrets.compare_digest(
            header[7:], runtime.token
        ):
            raise HTTPException(401, "Worker token không hợp lệ")
        return True

    @app.get("/api/health")
    def health():
        return {"worker": "online", "api": 1, "ready": runtime.ready}

    @app.get("/api/config", dependencies=[Depends(authorized)])
    def config():
        return {
            "ready": runtime.ready,
            "profile": runtime.profile,
            "max_words": MAX_WORDS if runtime.lite else 4000,
            "queue_limit": runtime.max_queue,
            "providers": {
                "vieneu": runtime.ready and not runtime.lite,
                "voice_studio": runtime.ready and not runtime.lite,
                "piper": runtime.ready and runtime.lite,
                "silent": runtime.ready and runtime.lite,
                "elevenlabs": runtime.eleven_enabled,
            },
            "formats": [
                {
                    "ratio": r,
                    "resolution": s,
                    "width": dimensions(r, s)[0],
                    "height": dimensions(r, s)[1],
                }
                for r in RATIOS
                for s in (("720p",) if runtime.lite else ("720p", "1080p"))
            ],
            "fps": [24] if runtime.lite else [24, 30],
            "max_seconds": MAX_SECONDS if runtime.lite else 600,
            "qualities": ["draft"] if runtime.lite else ["draft", "looks", "delivery"],
            "storyboard": runtime.lite,
            "director_effects": runtime.lite,
            "painted_assets": len(list(ASSETS.glob("*.webp"))) if runtime.lite else 0,
            "sound_design": not runtime.lite,
        }

    @app.get("/api/catalog", dependencies=[Depends(authorized)])
    def catalog():
        if runtime.lite:
            data = json.loads((PUBLIC / "catalog.json").read_text())
            result = data["styles"]
            for item in result:
                item["supported"] = item["id"] in LITE_STYLES
                item["thumbnail"] = False
                if item["supported"]:
                    item["profile"][
                        "description"
                    ] += " · Lite minh hoạ 2.5D theo phân cảnh (không chạy LumReels engine)."
            return {
                "source": "Pinned LumReels metadata; Lite narrative illustration adaptations",
                "count": len(result),
                "local_count": len(LITE_STYLES),
                "styles": result,
            }
        path = runtime.lumreels / "templates" / "catalog.json"
        try:
            items = json.loads(path.read_text())
        except (OSError, ValueError):
            items = []
        result = []
        for item in items:
            tid = str(item.get("id", ""))
            if not re.fullmatch(r"\d{3}", tid):
                continue
            profile = PROFILES.get(tid)
            thumb = runtime.lumreels / "templates" / "thumbs" / (tid + ".webp")
            result.append(
                {
                    "id": tid,
                    "name": str(item.get("name", "")),
                    "blurb": str(item.get("blurb", "")),
                    "category": str(item.get("category", "")),
                    "genre": str(item.get("genre", "")),
                    "supported": profile is not None,
                    "profile": style_data(profile) if profile else None,
                    "thumbnail": thumb.is_file(),
                }
            )
        return {
            "source": "LumReels pinned catalog",
            "count": len(result),
            "local_count": sum(i["supported"] for i in result),
            "styles": result,
        }

    @app.get("/api/catalog/{style}/thumbnail", dependencies=[Depends(authorized)])
    def thumbnail(style: str):
        if not re.fullmatch(r"\d{3}", style):
            raise HTTPException(404)
        path = runtime.lumreels / "templates" / "thumbs" / (style + ".webp")
        if not path.is_file():
            raise HTTPException(404)
        return FileResponse(path, media_type="image/webp")

    @app.post("/api/storyboard", dependencies=[Depends(authorized)])
    async def preview_storyboard(request: Request):
        if not runtime.lite:
            raise HTTPException(422, "Storyboard preview is currently Lite only")
        n = request.headers.get("content-length", "")
        if not n.isdigit() or int(n) > runtime.max_script_bytes + 2048:
            raise HTTPException(413, "Kịch bản quá dài")
        try:
            raw = await request.json()
            script = raw.get("script", "")
            if (
                not isinstance(script, str)
                or len(script.encode("utf-8")) > runtime.max_script_bytes
            ):
                raise ValueError()
            style = raw.get("style", "auto")
            if style not in LITE_STYLES | {"auto"}:
                raise ValueError()
            if style == "auto":
                style = (
                    "025"
                    if re.search(r"làng|ma|đêm|truyền thuyết", script.lower())
                    else "003"
                )
            ratio = raw.get("ratio", "9:16")
            if ratio not in RATIOS:
                raise ValueError()
            effects = DirectorEffects.model_validate(raw.get("effects", {}))
            captions = raw.get("captions", True) is True
            comparison_index = raw.get("comparison_index", 1)
            if not isinstance(comparison_index, int) or not 0 <= comparison_index < 90:
                raise ValueError()
            W, H = dimensions(ratio, "720p")
            w, h = max(2, W // 3), max(2, H // 3)

            def encode(image):
                data = io.BytesIO()
                image.save(data, format="JPEG", quality=79)
                return "data:image/jpeg;base64," + base64.b64encode(
                    data.getvalue()
                ).decode("ascii")

            def build():
                shots = plan_shots(split_script(script))
                result = []
                for i, shot in enumerate(shots):
                    item = asdict(shot)
                    if i < 12:
                        im = render_frame(w, h, shot, style, 1.1, 0.55, effects)
                        if captions:
                            draw_caption(im, shot.text, effects)
                        item["image"] = encode(im)
                    result.append(item)
                comparison = None
                if shots:
                    # Same art and framing, without the grading/atmosphere sliders.
                    common = NEUTRAL.model_copy(
                        update={
                            "art": effects.art,
                            "camera": effects.camera,
                            "caption_style": effects.caption_style,
                            "caption_size": effects.caption_size,
                            "caption_color": effects.caption_color,
                            "caption_position": effects.caption_position,
                        }
                    )
                    key = min(comparison_index, len(shots) - 1)
                    before = render_frame(w, h, shots[key], style, 1.1, 0.55, common)
                    after = render_frame(w, h, shots[key], style, 1.1, 0.55, effects)
                    comparison = {
                        "before": encode(before),
                        "after": encode(after),
                        "scene": key + 1,
                    }
                transitions = []
                if len(shots) > 1:
                    prev = render_frame(w, h, shots[0], style, 1.8, 0.95, effects)
                    current = render_frame(w, h, shots[1], style, 0, 0, effects)
                    delta = effects.transition_ms / 1000
                    transitions = [
                        encode(prev),
                        encode(
                            transition_frame(prev, current, delta * 0.5, 4, effects)
                        ),
                        encode(current),
                    ]
                return {
                    "shots": result,
                    "style": style,
                    "preview_count": min(12, len(shots)),
                    "effects": effects.model_dump(),
                    "comparison": comparison,
                    "transitions": transitions,
                }

            return await run_in_threadpool(build)

        except (ValueError, AttributeError, TypeError, ValidationError):
            raise HTTPException(422, "Worker Lite cần 1–90 từ lời đọc.") from None

    @app.get("/api/jobs", dependencies=[Depends(authorized)])
    def jobs():
        return {"jobs": manager.list()}

    @app.post("/api/jobs", status_code=202, dependencies=[Depends(authorized)])
    async def create_job(request: Request):
        # Bound request before multipart decoding. The voice file itself is spooled by Starlette.
        n = request.headers.get("content-length")
        if not n or not n.isdigit():
            raise HTTPException(411, "Cần Content-Length để giới hạn upload")
        if int(n) > runtime.max_voice_bytes + runtime.max_script_bytes + 500_000:
            raise HTTPException(413, "File quá lớn")
        async with request.form(
            max_files=2, max_fields=5, max_part_size=runtime.max_script_bytes + 20_000
        ) as form:
            try:
                settings = JobSettings.model_validate_json(
                    str(form.get("settings", "{}"))
                )
            except ValidationError as e:
                # Error messages only; avoid echoing untrusted input or private script.
                raise HTTPException(
                    422, "; ".join(str(x["msg"]) for x in e.errors())[:500]
                ) from None
            script = form.get("script", "")
            script_file = form.get("script_file")
            if isinstance(script_file, UploadFile):
                if isinstance(script, str) and script.strip():
                    raise HTTPException(422, "Chọn một: dán hoặc tải kịch bản.")
                if Path(script_file.filename or "").suffix.lower() not in (
                    ".txt",
                    ".md",
                ):
                    raise HTTPException(422, "Kịch bản phải là TXT hoặc Markdown.")
                data = await script_file.read(runtime.max_script_bytes + 1)
                if len(data) > runtime.max_script_bytes:
                    raise HTTPException(413, "Kịch bản quá dài")
                try:
                    script = data.decode("utf-8-sig")
                except UnicodeDecodeError:
                    raise HTTPException(422, "File cần mã hoá UTF-8") from None
            if not isinstance(script, str):
                raise HTTPException(422, "Kịch bản không hợp lệ")
            reference = form.get("voice_file")
            ext = None
            if isinstance(reference, UploadFile):
                if (
                    reference.size is not None
                    and reference.size > runtime.max_voice_bytes
                ):
                    raise HTTPException(413, "File giọng quá lớn")
                ext = Path(reference.filename or "").suffix.lower()
                if ext not in SUPPORTED_AUDIO:
                    raise HTTPException(422, "Định dạng file giọng không hỗ trợ")
                await reference.seek(0)
                reference = reference.file
            else:
                reference = None
            try:
                return await run_in_threadpool(
                    manager.submit, settings, script, reference, ext
                )
            except QueueFull as e:
                raise HTTPException(429, str(e)) from None
            except ValueError as e:
                raise HTTPException(422, str(e)) from None
            except RuntimeError as e:
                raise HTTPException(503, str(e)) from None

    @app.get("/api/jobs/{job_id}", dependencies=[Depends(authorized)])
    def status(job_id: str):
        try:
            return manager.get(job_id)
        except KeyError:
            raise HTTPException(404, "Job không tồn tại") from None

    @app.post("/api/jobs/{job_id}/cancel", dependencies=[Depends(authorized)])
    def cancel(job_id: str):
        try:
            return manager.cancel(job_id)
        except KeyError:
            raise HTTPException(404, "Job không tồn tại") from None

    @app.delete("/api/jobs/{job_id}", dependencies=[Depends(authorized)])
    def delete(job_id: str):
        try:
            manager.delete(job_id)
            return {"deleted": True}
        except KeyError:
            raise HTTPException(404, "Job không tồn tại") from None
        except ValueError as e:
            raise HTTPException(409, str(e)) from None

    @app.get("/api/jobs/{job_id}/download/{kind}", dependencies=[Depends(authorized)])
    def download(job_id: str, kind: str):
        if kind not in ("video", "captions"):
            raise HTTPException(404)
        try:
            p, title = manager.artifact(job_id, kind)
        except KeyError:
            raise HTTPException(404, "Không tìm thấy file") from None
        except ValueError as e:
            raise HTTPException(409, str(e)) from None
        safe = re.sub(r"[^\w\- ]", "", title, flags=re.UNICODE).strip()[:70] or "video"
        return FileResponse(
            p,
            filename=safe + (".mp4" if kind == "video" else ".srt"),
            media_type="video/mp4" if kind == "video" else "application/x-subrip",
        )

    app.mount("/", StaticFiles(directory=PUBLIC, html=True), name="web")
    app.state.manager = manager
    return app


def main():
    import uvicorn

    runtime = get_runtime()
    host = os.getenv("STUDIO_BIND_HOST", "127.0.0.1")
    if (
        host not in ("127.0.0.1", "::1", "localhost")
        and os.getenv("STUDIO_ALLOW_REMOTE") != "1"
    ):
        raise SystemExit(
            "Remote bind requires STUDIO_ALLOW_REMOTE=1, explicit token, trusted TLS proxy and exact allowed origins."
        )
    if host not in ("127.0.0.1", "::1", "localhost") and not os.getenv(
        "STUDIO_WORKER_TOKEN"
    ):
        raise SystemExit("Remote worker requires explicit STUDIO_WORKER_TOKEN.")
    port = int(os.getenv("PORT", os.getenv("STUDIO_PORT", "8765")))
    print(f"Video Studio: http://{host}:{port}")
    if host in ("127.0.0.1", "::1", "localhost"):
        print("Worker token (private, don't share):", runtime.token, flush=True)
    uvicorn.run(create_app(runtime), host=host, port=port, access_log=False)


if __name__ == "__main__":
    main()
