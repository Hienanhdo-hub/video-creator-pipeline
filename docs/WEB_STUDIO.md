# Web Studio — vận hành & triển khai

## 1. Chạy đầy đủ trên máy render

Yêu cầu Linux, Node 22+, Python 3.12, Blender, FFmpeg với rubberband; CPU/memory phù hợp với VieNeu và Chrome. Trong repo:

    ./bootstrap.sh
    ./run-web.sh

Mở địa chỉ http://127.0.0.1:8765 trên máy đó. Worker tạo token riêng 32 byte lưu jobs/web/worker.token (0600), hoặc nhận STUDIO_WORKER_TOKEN từ môi trường. Nhập token vào **Kết nối worker**. Token chỉ ở bộ nhớ trình duyệt, không gửi đến nhà host frontend, không lưu localStorage. Không sao chép token vào log/chat/public repo. Sau khi connect, nhập/paste hoặc tải TXT/MD, chọn kích thước, thời lượng, FPS, style, provider và nhấn **Tạo video**. Job thật chạy subprocess, có tiến độ, cancel, xem và tải MP4/SRT sau QA.

Local worker mặc định bind loopback. Không cần kết nối tài khoản GitHub hay provider ở frontend. Nếu muốn dùng worker ở máy khác thì máy đó phải do bạn quản lý, chạy worker sau HTTPS reverse proxy có quyền truy cập riêng, với STUDIO_ALLOW_REMOTE=1, token mạnh và allowlist origin chính xác. Không dùng tunnel công khai, không anonymous render job, không tự đăng video.

## 2. Hosting frontend miễn phí (Render hoặc Vercel)

Đây là **static frontend thực sự**, không giả lập backend. Heavy worker chạy ở máy render riêng. Deploy giao diện không tải model, Blender, FFmpeg, sample, voice embedding, kịch bản riêng hoặc video riêng lên Vercel/Render.

### Render

1. Đăng nhập Render bằng tài khoản của bạn, kết nối repo GitHub.
2. New → Static Site. Branch main, repository root (trống), build command: echo "Static Video Studio ready", Publish Directory: web/public. Hoặc dùng render.yaml (static service).
3. Sau khi có HTTPS URL, thêm **chính xác URL gốc** vào môi trường worker:

   export STUDIO_ALLOWED_ORIGINS=https://YOUR-SITE.onrender.com
   ./run-web.sh

4. Trên giao diện hosted, mở **Kết nối worker**, nhập URL worker mà trình duyệt truy cập được và token riêng. Worker nằm trên cùng máy có thể dùng http://127.0.0.1:8765. Trình duyệt có thể hỏi quyền mạng nội bộ hoặc cấm public-to-loopback; nếu vậy mở trực tiếp http://127.0.0.1:8765 (same-origin) hoặc dùng HTTPS worker riêng đã được cấp quyền.
5. Không tự tạo dịch vụ paid; không nhập API key ở trang static.

### Vercel

Import repo, framework preset Other, root repo, build command: echo "Static Video Studio ready", output web/public (vercel.json đã có). Dùng domain HTTPS Vercel như allowlist ở bước trên. Hosting Hobby có điều khoản giới hạn sử dụng (đọc chính sách trước khi dùng thương mại).

### Vì sao không render video nặng trên free backend?

- [Render Free](https://render.com/docs/free) dừng khi idle, local filesystem ephemeral; [Render pricing](https://render.com/pricing) free web service có 512 MB RAM. Không phù hợp Python voice model, nhiều tiến trình Chromium, Blender và hàng đợi MP4 dài.
- [Vercel Functions limits](https://vercel.com/docs/functions/limitations) và [Hobby](https://vercel.com/docs/plans/hobby): giới hạn bundle, memory/CPU, duration; Chromium/model đã lớn, worker render nhiều phút và cần lưu job/video. Không phải runtime đáng tin cho workflow này.
- Dockerfile chỉ dành cho máy/VPS mà bạn có quyền và tài nguyên đủ; không phải blueprint Render Free backend. Chưa kiểm thử Docker image hoàn chỉnh trên máy trống. Không tạo VPS/tài khoản, hay nâng cấp trả phí tự động.

## 3. Luồng provider

- VieNeu preset: offline, tiếng Việt, model pin 3.9.1. Default.
- Voice Studio: worker chạy prepareClone chính thức của LumReels + VieNeu embed/infer offline. Chỉ nhận mẫu audio 10–180 s, ≤30 MB, file có format hợp lệ; yêu cầu checkbox xác nhận sở hữu/được phép. Mẫu/embedding giữ riêng trong job local. Không gửi ElevenLabs.
- ElevenLabs: server admin đặt STUDIO_ENABLE_ELEVENLABS=1 và ELEVENLABS_API_KEY qua môi trường worker. UI chỉ nhập Voice ID/model, phải tick điều khoản từng job về chuyển lời đọc ra ngoài và dùng credits. [API convert](https://elevenlabs.io/docs/api-reference/text-to-speech/convert). Không có key trong frontend, Git, tool stdout; không tự fallback sang provider có phí. Khi chưa bật, yêu cầu ElevenLabs bị từ chối.
- Không tự publish social media.

## 4. Kiến trúc

Static UI (web/public) → authenticated HTTP API worker → persistent local job queue (jobs/web) → studio.py → measured voice cues → Blender F-curve rig → LumReels / HyperFrames → FFmpeg mux, full decode and ffprobe → MP4 + caption download.

API dùng bearer token trên mỗi private endpoint. /api/health chỉ cho biết online/ready. Catalog lấy từ actual pinned LumReels templates/catalog.json; local adapters có select/enabled và các mẫu còn lại đặt disabled (cần authoring scene riêng, không hứa toàn bộ catalog native đã tích hợp). Các local profile trong studio_options.py điều khiển palette, effect, motif và renderer. Chọn 9:16, 16:9, 1:1, 4:3, 3:4; 720p/1080p là cạnh ngắn; tỷ lệ ngang/vuông được phối nền phù hợp, giữ artwork vùng trung tâm, caption không kéo giãn. LumReels render nội bộ 30fps; FFmpeg xuất 24/30fps đã chọn. Auto duration hoặc manual 3–600 sec.

Job IDs do server tạo, không lấy path/shell command từ người dùng. Mỗi job có thư mục riêng; không serve jobs qua static. Upload giới hạn và ffprobe audio. Queue concurrency 1, trạng thái JSON atomically, khởi động lại đánh dấu job active là interrupted; cancel chạy process group. Delete là thao tác rõ ràng trên job đã kết thúc. Không có auto-purge mà người dùng chưa yêu cầu. CORS allowlist chính xác, token không nằm URL, browser blob download sau xác thực.

## 5. Mở rộng, tối ưu dần

- Thêm profile từ actual catalog: studio_options.py + xử lý màu/animation trong visuals.js. Không gọi tất cả template là đã hỗ trợ nếu chỉ có một label.
- Thêm provider: voice_providers.py, CLI validation, JobSettings, UI; provider external bắt buộc opt-in và server secret.
- Stage settings/progress có schema trong webapp/models.py và typed helpers studio_options.py. Các stage giữ audio, timeline, .blend, intermediate chapters; CLI resume tách prepare/render. Test bằng kịch bản generic, media riêng không commit.
- Không để script thật, sample, embedding, generated video, logs hoặc .env/worker token trong Git. Luôn kiểm sha/diff trước push.

Xem README.md để chạy CLI tương thích cũ.

## 6. Kiểm thử bản web

- 11 unit/API tests: dimension/adapter, auth, catalog, strict options, queue/cancel/delete, exact CORS, authenticated download, mocked ElevenLabs (không gọi API thật).
- E2E Chrome trên worker cục bộ: đọc đúng 163 mẫu LumReels, 15 local adapters; chọn kiểu 022, 16:9, 720p, 24fps; tạo video mẫu 8 s, job thứ hai huỷ được, MP4 1280×720 đúng 24fps và decode toàn file thành công. Browser xem video metadata đúng và kết nối/preview thực tế thành công; authenticated download trả 200 đúng 1,003,380 byte và browser nhận Blob đúng số byte, bắt đầu download. Chrome headless sandbox huỷ khâu ghi file tải về nên không xác nhận lưu xuống đĩa qua headless. Tải MP4 thực tế cần kiểm trên trình duyệt của bạn.
- Mobile 390px: không tràn ngang. Desktop và mobile screenshot kiểm tra trực quan. Voice Studio clone adapter đã kiểm thử với mẫu tổng hợp có quyền trước đó; UI cấm clone nếu chưa đồng ý và cấm ElevenLabs nếu worker không cấu hình/đồng ý.
- Không dùng API ElevenLabs trả phí, không sử dụng file giọng riêng trong bài kiểm thử, không tự xuất bản.

## Free online Lite worker (Render)

The free profile is separate from Full. It runs original low-memory procedural
illustrated story scenes inspired by five catalog guidance IDs, optional existing
Piper narration, AAC and timed outlined subtitles. The new Petite Studio UI has a
private storyboard viewer and silent visual-only mode. It does not generate music
or sound effects in Lite.
Limit: 30 seconds, 90 spoken words, 720p / 24 fps draft, one active job.
Art is drawn at 480px short edge and upscaled to 720p. Rule-based shot planning
recognizes Vietnamese scene/action terms (villages, doors, bedrooms, forests,
rivers, desks, markets), consistent character wardrobes, foreground depth and
close/medium/wide/reveal camera positions. The authenticated `/api/storyboard`
returns the scene plan plus up to 12 actual JPEG preview frames, without creating
a job or saving scripts. A muted preview uses estimated timing; narrated jobs use
measured cue starts and ends. Unsupported script concepts can still produce generic
illustrations; this is not AI text-to-video. No Blender, actual
LumReels/HyperFrames renderer, Voice Studio clone, or ElevenLabs in this
profile; use a dedicated Full worker for those. It is not a full-quality render.

### Atelier 03: original painted art and the director rack

The existing Studio now includes an embossed, breathing HIỀN ANH ĐỖ signature,
new film-art thumbnails, and a director panel built on the same form/queue.
The bundled `assets/story-paint` pack contains eight detailed original nighttime
environments and eight transparent actor/action sprites (including an eerie
black-eyed portrait and a fictional under-bed creature). Matching Vietnamese
horror scenes use compositing, actor pose/position motion and camera dolly; other
settings/characters fall back to procedural drawing. It is not a universal
AI-generated video model or a 3D skeletal animation engine.

Six one-click looks plus sixteen individually adjustable controls cover
art source, color grade, exposure, contrast, saturation, mist, grain, vignette,
camera movement, particle/rain weather, cut/dissolve/fade and transition length,
plus burned-caption style, size, color and position. Reset restores Cinema.
The private storyboard endpoint uses the same renderer/effect schema and returns
actual scene preview frames, before/after comparison of a selectable shot, and
three transition frames. The rendered MP4 uses those exact settings; `qa.json`
records the settings and verified dimensions. No captions persist beyond their
measured cue end, and crossfades only blend the visual layer (no old caption).
The art is reusable original project source, not footage from the reference URL.
For an audio-free review use the silent provider; existing Piper is available
when selected, but Lite does not synthesize new music or sound effects.
H.264 uses a single encoding thread, veryfast preset / CRF22 to balance texture
quality and Free worker transfer size. Keep all private scripts and outputs out of Git.

On Render, create a Free Docker web service in the authorized workspace from
main, Dockerfile path `./Dockerfile.lite`, root directory empty, health check
`/api/health`. Use server-side env var `STUDIO_WORKER_TOKEN` generated by Render
(minimum 24 chars) and `STUDIO_ALLOWED_ORIGINS` set to the exact hosted studio
origin. Do not paste credentials into source, issue comments, or chat. The
service provides its same-origin UI too. Render uses HTTPS and supplies PORT.
Connect using the service URL and your privately retrieved token; it lives
only in the current browser tab's memory. Free services may sleep, restart
and lose all job files; download promptly. Only five recent jobs are kept;
expired jobs are purged on next submission. No public job submission.
See https://render.com/docs/free.
