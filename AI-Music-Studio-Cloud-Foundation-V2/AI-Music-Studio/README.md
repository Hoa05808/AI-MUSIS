# AI Music Studio — Desktop V1 + Cloud Foundation V2

Dự án gồm FastAPI Backend và ứng dụng Windows Desktop viết bằng C# WinForms .NET 8.

## Chức năng MVP hiện có
- Backend quản lý dự án, tài nguyên audio/image, phân tích audio và render video.
- Desktop kết nối Backend bằng URL + API Key.
- Tạo/chọn dự án, upload nhạc/ảnh, xem danh sách tài nguyên.
- Phân tích thời lượng/BPM ước tính.
- Gửi render 16:9 hoặc 9:16, theo dõi trạng thái và tải MP4.
- SQLite mặc định, có thể cấu hình PostgreSQL; Docker hỗ trợ triển khai Backend.
- Tài liệu kiến trúc, database, API, cài đặt, bảo mật, Desktop và Cloud.

## AI Studio (mới)
Desktop có quy trình 4 bước: **Xu hướng → Nhạc AI → Cảnh phố → Xuất video**, và nút chạy tự động cả 4 bước.
Khi chưa có API key, các bước chạy ở chế độ thử. Cách lấy key: `docs/12_AI_STUDIO.md`.

## Chạy Backend trên Windows
Yêu cầu Python 3.11+ và FFmpeg/FFprobe:
```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Kiểm tra `http://127.0.0.1:8000/health`.

Chạy trên 1 máy **không cần Redis/Docker**: không cần file `.env`, Backend dùng SQLite, thư mục `./storage`,
và tự render ngay trong tiến trình API (`RENDER_BACKEND=auto` → `local` khi không thấy Redis).
API Key mặc định khi phát triển là `change-this-to-a-long-random-secret`. Muốn đổi, tạo `.env` chỉ gồm:
```
APP_ENV=development
API_KEY=chuoi-bi-mat-cua-ban
RENDER_BACKEND=local
```
Không copy `.env.example` cho chạy cục bộ: file đó dành cho Docker (PostgreSQL/Redis trong container).

## Chạy Desktop
Cài .NET 8 SDK, sau đó:
```powershell
cd desktop\AIMusicStudio.Desktop
dotnet restore
dotnet run
```
Trong Desktop nhập `http://127.0.0.1:8000` và cùng API Key trong `.env`.

## Đóng gói Desktop
```powershell
dotnet publish -c Release -r win-x64 --self-contained true /p:PublishSingleFile=true /p:IncludeNativeLibrariesForSelfExtract=true -o .\publish
```

## Cloud Foundation V2

V2 bổ sung PostgreSQL, Redis, Celery worker riêng, Docker health checks, volume lưu trữ dùng chung và giới hạn worker concurrency=1 cho VPS 2 vCPU/4GB. Xem `docs/11_CLOUD_FOUNDATION_V2.md`.

Lưu ý: V2 mới là nền tảng Cloud cho API/render queue. Chưa phải sản phẩm thương mại hoàn chỉnh: Web Dashboard có xác thực, người dùng/nhóm quyền, R2, tích hợp nhà cung cấp AI tạo nhạc, thanh toán/hạn mức, lịch phát hành và OAuth mạng xã hội vẫn là các hạng mục tiếp theo.

## Tài liệu
Đọc theo thứ tự:
1. `docs/01_PROJECT_SPECIFICATION.md`
2. `docs/02_ARCHITECTURE.md`
3. `docs/03_DATABASE.md`
4. `docs/04_API.md`
5. `docs/05_INSTALLATION.md`
6. `docs/06_USER_MANUAL.md`
7. `docs/07_SECURITY_AND_AUTOMATION.md`
8. `docs/08_TESTING.md`
9. `docs/09_DESKTOP_GUIDE.md`
10. `docs/10_CLOUD_DESKTOP_DEPLOYMENT.md`
11. `docs/11_CLOUD_FOUNDATION_V2.md`
12. `docs/12_AI_STUDIO.md`

## Phạm vi và giới hạn
Đây là bản V1 nền tảng có thể chạy thử, không phải sản phẩm thương mại hoàn chỉnh. Chưa tích hợp dịch vụ tạo nhạc AI, tạo ảnh/video AI, đăng mạng xã hội, đăng nhập người dùng, hàng đợi production hoặc giao diện Web. Cần hoàn thiện các phần này và kiểm thử trên môi trường mục tiêu trước khi đưa vào khai thác.
