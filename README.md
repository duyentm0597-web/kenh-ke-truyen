# Bí Ẩn Có Thật: kênh kể chuyện tự động bằng AI

Pipeline: **truyện có thật từ nguồn nước ngoài → kịch bản tiếng Việt → giọng đọc theo tâm trạng → video minh họa có phụ đề** (dọc 9:16 cho TikTok/Shorts/Reels, ngang 16:9 cho YouTube/Facebook).

## Chạy trên máy

```bash
pip install -r requirements.txt          # cần ffmpeg trong PATH
python run.py stories/dyatlov-pass.json  # dựng 1 truyện, giọng offline
python run.py --all --voice edge         # dựng tất cả, giọng Microsoft Edge (cần internet)
```

Kết quả nằm trong `output/<id>/`: `*_doc.mp4`, `*_ngang.mp4`, phụ đề `.srt`, và `mo-ta-dang-bai.txt` (mô tả + nguồn + hashtag để đăng).

## Tự động hoàn toàn (GitHub Actions)

Workflow `.github/workflows/render.yml` chạy mỗi ngày 8 giờ sáng (giờ VN) hoặc bấm tay ở tab **Actions**:
1. Lấy chủ đề tiếp theo trong `ideas.txt`, đọc bài Wikipedia tiếng Anh.
2. Claude viết lại thành kịch bản tiếng Việt (cần secret `ANTHROPIC_API_KEY`).
3. Dựng video, tải về ở mục **Artifacts** của lần chạy.

## Cấu trúc truyện (`stories/*.json`)

- `genre`: `history` | `horror` | `mystery` → quyết định giọng đọc, tốc độ, tiếng vọng, nhạc nền, màu sắc (`ketruyen/presets.py`).
- `scenes[].motif`: tên tranh minh họa (xem `ketruyen/art.py`). Muốn dùng ảnh riêng (ảnh AI, ảnh public domain) thì đặt `assets/<motif>.jpg`.
- `sources`: luôn ghi nguồn, hiện ở cuối video và trong mô tả.

## Giấy phép tài nguyên

- Giọng offline: Piper `vi_VN-vais1000-medium` (dữ liệu VAIS-1000, CC BY 4.0, ghi công VAIS).
- Nhạc nền và hình minh họa: tự tạo bằng code, không dùng tài nguyên có bản quyền.
- Nội dung: viết lại bằng lời mới, có ghi nguồn; không sao chép nguyên văn.

## Dùng các repo bạn đã fork

| Repo | Dùng để |
|---|---|
| `newspaper4k` | Đã tích hợp: `--url` đọc bài từ web nước ngoài bất kỳ để viết kịch bản |
| `postiz-app` | Bước tiếp theo: tự đăng lịch lên YouTube, TikTok, Facebook |
| `python-you-upload` / `youtube-skill` | Đăng YouTube kèm thumbnail, tiêu đề, thẻ |
| `whisperX` | Căn phụ đề chính xác từng chữ theo giọng đọc |
| `ComfyUI` + `IP-Adapter` | Thay tranh vẽ bằng ảnh minh họa AI cùng phong cách (đặt vào `assets/`) |

## Giọng đọc nam

Giọng mặc định của kênh là **NamMinh (nam)** qua `--voice edge`. Máy không vào được dịch vụ Edge thì chạy `make_voice.py` trên máy có internet rồi đặt `KETRUYEN_VOICE_CACHE=voice_cache`.
