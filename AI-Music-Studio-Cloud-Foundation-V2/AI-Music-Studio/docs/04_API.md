# API quick reference

All `/api/*` routes require `X-API-Key`.

- `GET /health`
- `POST /api/projects` JSON `{ "name": "...", "genre": "Vinahouse" }`
- `GET /api/projects`
- `POST /api/projects/{project_id}/assets?kind=audio|image` multipart `file`
- `POST /api/assets/{asset_id}/analyze`
- `POST /api/render-jobs` JSON `{ "project_id":"...", "audio_asset_id":"...", "image_asset_id":"...", "aspect":"16:9" }`
- `GET /api/render-jobs/{job_id}`
- `GET /api/render-jobs/{job_id}/download`

Interactive API docs: `/docs`.

## GET /health
Không cần API Key. Trả `status`:
- `ok` — database hoạt động (và Redis + ít nhất 1 worker khi dùng Celery).
- `degraded` (HTTP 200) — chế độ Celery nhưng chưa có worker nào trả lời; job render sẽ nằm chờ.
- `error` (HTTP 503) — chế độ Celery nhưng không kết nối được Redis.
Kèm `render_backend` (`local`/`celery`), `redis`, `workers`.

## Upload
Tệp được ghi theo từng khối, không giữ toàn bộ trong RAM. Vượt `MAX_UPLOAD_MB` → 413 (từ chối sớm nếu `Content-Length` đã vượt). Tệp rỗng → 400.

## Phân tích nhạc
Chế độ Celery: chạy trên worker, API chờ tối đa `ANALYSIS_TIMEOUT_SECONDS` (mặc định 900) rồi trả 504. Chế độ local: chạy trong tiến trình API.

## Trạng thái render job
`queued` → `running` → `completed` | `failed`. `retrying`: lỗi tạm thời (I/O, mạng…), worker sẽ tự thử lại tối đa 2 lần — client nên tiếp tục chờ. Lỗi do dữ liệu đầu vào (FFmpeg từ chối tệp, thiếu asset) chuyển thẳng sang `failed`, không retry.
Chế độ local: khi Backend khởi động lại, các job `queued`/`running`/`retrying` được tự đưa lại vào hàng đợi (chỉ chạy 1 tiến trình uvicorn, không dùng `--workers`).


## GET /api/projects/{project_id}/assets
Yêu cầu `X-API-Key`. Trả danh sách tài nguyên audio/image thuộc dự án để Desktop khôi phục lựa chọn sau khi khởi động lại.
