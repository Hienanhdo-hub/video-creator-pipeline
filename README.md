# Video Creator Pipeline — Vietnamese faceless storytelling

Bộ công cụ chạy cục bộ để biến kịch bản thành video dọc. **Kịch bản → VieNeu/Voice Studio → timeline lời đọc → Blender → LumReels + HyperFrames → FFmpeg → MP4.** Chạy mặc định không cần API trả phí, không tự đăng video.

## Web Studio

Đã có giao diện web tiếng Việt để điền kịch bản, chọn animation LumReels, nguồn giọng, tỷ lệ/độ phân giải/FPS, xem hàng đợi và tải MP4. Chạy `./bootstrap.sh` một lần rồi `./run-web.sh`, mở http://127.0.0.1:8765 và nhập worker token riêng. Có cấu hình static hosting Render/Vercel miễn phí, kết nối worker riêng; heavy render không chạy trên free serverless. Xem [WEB_STUDIO.md](docs/WEB_STUDIO.md).

## Cài lần đầu

Yêu cầu Linux x86-64, Python 3.12, Node 22+, Git, FFmpeg/FFprobe có filter rubberband, Blender 4.3+. CPU AVX2/VNNI cho ONNX int8 đã thử nghiệm. RAM 8 GB trở lên, ổ đĩa dành cho dependency/model/frames. Internet để tải tool/model lần đầu, không cần API key.

    ./bootstrap.sh

Bootstrap clone LumReels chính thức tại commit 49ac3bd2c727b4bb687155f7fb7aa62d2a8656a3 (không bundle repo gốc), npm ci theo lockfile và setup đã kiểm tra, cài VieNeu 3.9.1, Chrome Headless Shell 159.0.8154.112, trọng số model ONNX CPU int8 đúng revision. Cache nằm trong .runtime, không commit.

Nếu đã cài các thành phần ở nơi khác, dùng trực tiếp studio.py trong môi trường Python tương ứng với --lumreels, --chrome, --work.

## Dùng hằng ngày

    ./run-video.sh examples/sample.md output.mp4 --title "CHUYỆN KỂ"

Kịch bản Markdown hoặc TXT tiếng Việt. Có thể chia mốc thời gian hoặc dùng đoạn văn. Câu thoại nhân vật dùng cặp <CHAR>...</CHAR>; ghi chú (SFX: ...) không được đọc. Đặt --duration 30 nếu bản thảo không có mốc thời gian. Không cần cung cấp ảnh riêng cho motif có sẵn.

File riêng gồm video, narration.wav, soundtrack.wav, captions.srt, timeline.json, motion.blend, motion.json, qa.json và cache từng chapter ở thư mục jobs/. Không đưa lên Git.

### Giọng mẫu (Voice Studio)

Chỉ dùng --consent nếu **đây là giọng của bạn hoặc bạn có sự cho phép của người nói**.

    ./run-video.sh script.md output.mp4 --title "CHUYỆN KỂ" --voice-ref /path/to/authorized-reference.wav --consent

Adapter gọi prepareClone chính thức của LumReels Voice Studio để chọn đoạn tham chiếu mono 48kHz. VieNeu mã hóa speaker embedding/ref codes và đọc offline. File tham chiếu và vector giọng chỉ ở job, không upload vào Git. Nếu chưa có quyền clone, chọn preset được cấp phép:

    ./run-video.sh script.md output.mp4 --voice "Xuân Vĩnh"

Fallback Piper chỉ dùng khi chủ động chọn --engine piper và --piper-model (cài piper-tts riêng); không phải voice clone. Không tự fallback âm thầm.

## Flow thực tế

1. Parse tiêu đề, thời lượng, loại bỏ chú thích sản xuất, chia lời đọc thành cụm. Nếu cần viết lại, agent chuẩn bị kịch bản Markdown riêng.
2. VieNeu on-device tạo từng cụm, xử lý riêng thoại nhân vật; count được đọc từng từ với khoảng ngắt và hiệu ứng. Căn tốc độ theo mỗi đoạn.
3. Sinh timeline dựa trên thời lượng audio thật và chọn motif bằng từ khóa tiếng Việt. Có 16 motif dân gian/kinh dị với chuyển động vật thể, người đi bộ, ánh sáng, khói, đồ vật, mắt.
4. Blender tạo rig keyframe Bézier cho camera, actor, light. Export giá trị F-curves đúng frame 30fps. HTML dùng dữ liệu rig và vẽ khung như hàm của t.
5. LumReels engine/render.mjs và VideoScene runtime được gọi thực tế; HyperFrames 0.9.102 lấy frame từ Chrome headless. Tham khảo textual guidance 025 (tranh khắc gỗ), 029 (kinh dị), 024 (vách/đuốc), 032 (rối bóng), không sao chép footage. Caption Be Vietnam Pro trong vùng an toàn.
6. Score và SFX tổng hợp theo motif/timeline, nhạc hạ khi có lời. FFmpeg ghép chapter với AAC, H.264 1080×1920 30fps. Kiểm FFprobe và decode toàn file.

Renderer chuyên **chuyện kể/faceless Việt**. Script khác vẫn phát lời và tạo video, nhưng ngoài niche có thể cần motif mới. Tùy chỉnh --plan với {"kinds":{"0":"key","3":"village"}} hoặc thêm motif trong visuals.js theo AGENTS.md; không cần thay engine. Remotion không bắt buộc vì LumReels đã tích hợp HyperFrames. Không tự gọi ElevenLabs/Claude API.

## Resume và kiểm tra

CLI trực tiếp có --prepare-only và --render-only:

    .runtime/voice/bin/python studio.py --script examples/sample.md --out output.mp4 --work jobs/demo --lumreels .runtime/lumreels --chrome "$(find .runtime/chrome -type f -name chrome-headless-shell -print -quit)" --title "CHUYỆN KỂ" --prepare-only

Export HF_HOME=.runtime/models và HF_HUB_OFFLINE=1 (hoặc dùng run-video.sh). Sau đó chạy lại lệnh trên với --render-only. Mỗi script hoặc giọng thay đổi dùng job mới; resume cùng job cho cùng nội dung. Không chia sẻ file giọng, cache, lời riêng tư hoặc mã tham chiếu.

    .runtime/voice/bin/python -m unittest discover -s tests
    node --check visuals.js

Cổng nhận: 1080×1920, 30fps, H.264 + AAC, runtime đúng timeline, decode toàn bộ không lỗi. Xem đầu/cuối và cao trào, kiểm font và nghe giọng nếu có thể. HyperFrames có thể cảnh báo static lint về bridge GSAP trước async font setup trong runtime LumReels; không giao video blank hoặc thiếu caption chỉ vì exit code thành công. Không tự publish.

Xem LICENSES.md về dependencies. Không có script/giọng/video riêng tư của người dùng trong repo.

### Kiểm thử đã chạy

- 3 unit tests pass; JavaScript và shell syntax pass.
- Chạy đúng daily runner trên ví dụ công khai: MP4 8 giây, 1080×1920, 30fps, H.264/AAC; full decode pass.
- Voice Studio prepareClone và VieNeu encode_reference + infer đã chạy với **mẫu giọng tổng hợp thử nghiệm được phép**; không phải giọng riêng của bất kỳ người dùng.
- Prefetch toàn bộ trọng số pinned thành công. Blender xuất rig, LumReels/HyperFrames render video dài; sửa vùng an toàn mắt ở cảnh kết.
- Bootstrap chưa được chạy toàn bộ trên máy trắng khác; các thành phần, prefetch và daily runner đã test trong môi trường cài đặt thực tế.
