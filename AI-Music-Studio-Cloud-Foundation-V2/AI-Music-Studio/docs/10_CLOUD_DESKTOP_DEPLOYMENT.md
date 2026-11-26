# 10 — Triển khai Cloud + Desktop + Web (lộ trình)

## Giai đoạn hiện tại: Cloud API + Desktop Client
1. Tạo VPS Ubuntu 22.04/24.04, tối thiểu 2 vCPU, 4 GB RAM cho thử nghiệm; cần thêm dung lượng đĩa theo dung lượng video.
2. Cài Docker Engine và Docker Compose Plugin.
3. Đưa thư mục Backend lên VPS.
4. Tạo `.env` từ `.env.example`, đặt `API_KEY` dài và ngẫu nhiên, `APP_ENV=production`.
5. Chạy `docker compose up --build -d`.
6. Mở firewall chỉ các cổng cần thiết; không công khai cổng database.
7. Cấu hình reverse proxy Nginx/Caddy và HTTPS trước khi dùng qua Internet.
8. Trong Desktop, đặt Backend URL thành `https://api.domain-cua-ban.vn`.

## Lưu ý Docker
Bản MVP ban đầu có thể cần cài FFmpeg trong image Docker. Kiểm tra Dockerfile và log container:
```bash
docker compose logs -f
docker compose exec api ffmpeg -version
```
Nếu image chưa có FFmpeg, thêm cài đặt package `ffmpeg` vào Dockerfile rồi build lại.

## Giai đoạn Web
Web client sẽ gọi cùng các API `/api/...`. Cần bổ sung:
- CORS giới hạn đúng domain.
- Xác thực người dùng (không nhúng API Key dùng chung trong JavaScript trình duyệt).
- Phân quyền theo user/project.
- Rate limiting, audit log, quản lý phiên và reset mật khẩu.

## Giai đoạn server tự động
Trước khi chạy không cần người can thiệp:
- Thay thread render MVP bằng Redis + Celery/RQ/Arq worker.
- PostgreSQL cho dữ liệu; object storage (S3-compatible) cho media.
- Retry có giới hạn, timeout, dead-letter queue, giám sát worker.
- Hạn mức chi phí AI và dung lượng; cảnh báo khi vượt ngưỡng.
- Bước duyệt nội dung và kiểm tra quyền thương mại trước khi đăng.
- Kết nối nền tảng qua API/OAuth chính thức; không dùng cách đăng nhập giả lập hoặc vượt giới hạn nền tảng.

## Sao lưu
Sao lưu PostgreSQL và thư mục/object storage độc lập; kiểm thử phục hồi định kỳ. Không coi snapshot VPS là bản sao lưu duy nhất.
