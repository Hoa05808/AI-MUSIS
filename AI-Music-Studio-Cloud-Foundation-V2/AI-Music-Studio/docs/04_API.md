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


## GET /api/projects/{project_id}/assets
Yêu cầu `X-API-Key`. Trả danh sách tài nguyên audio/image thuộc dự án để Desktop khôi phục lựa chọn sau khi khởi động lại.
