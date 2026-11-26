# 09 — Hướng dẫn Desktop Client

## Mục tiêu
Desktop Client là ứng dụng Windows C# WinForms (.NET 8) kết nối FastAPI Backend qua HTTP/HTTPS và API Key.

## Chức năng trong bản này
1. Cấu hình địa chỉ Backend và API Key.
2. Kiểm tra Backend qua `/health`.
3. Tạo dự án và tải danh sách dự án.
4. Tải tệp nhạc và ảnh nền lên dự án.
5. Khôi phục danh sách tài nguyên từ Backend.
6. Phân tích nhạc (thời lượng, BPM ước tính).
7. Gửi yêu cầu render 16:9 hoặc 9:16, theo dõi tiến độ và tải MP4.

## Yêu cầu
- Windows 10/11 64-bit.
- .NET 8 SDK để biên dịch; hoặc .NET 8 Desktop Runtime để chạy bản publish.
- Backend đã chạy và truy cập được từ máy Desktop.
- Backend có FFmpeg và FFprobe trong PATH hoặc cấu hình đúng `FFMPEG_BIN`, `FFPROBE_BIN`.

## Chạy ở chế độ phát triển
Mở PowerShell tại thư mục `desktop\AIMusicStudio.Desktop`:
```powershell
dotnet restore
dotnet run
```

## Tạo bản phát hành Windows
```powershell
dotnet publish -c Release -r win-x64 --self-contained true `
  /p:PublishSingleFile=true /p:IncludeNativeLibrariesForSelfExtract=true `
  -o .\publish
```
Chạy `publish\AI Music Studio.exe`.

## Cấu hình Backend
- Local: `http://127.0.0.1:8000`
- Cloud: `https://api.ten-mien-cua-ban.vn`
- API Key phải trùng với `API_KEY` trong file `.env` của Backend.
- Desktop lưu cấu hình tại `%AppData%\AIMusicStudio\settings.json`. Không chia sẻ file này vì chứa API Key.

## Luồng sử dụng
1. Khởi động Backend.
2. Mở Desktop, nhập Backend URL và API Key, bấm **Kết nối Backend**.
3. Tạo dự án hoặc chọn dự án đã có.
4. Tải nhạc và ảnh nền lên.
5. Chọn tệp nhạc rồi bấm **Phân tích nhạc** nếu muốn xem BPM/thời lượng.
6. Chọn nhạc, ảnh, tỷ lệ video rồi bấm **Tạo video**.
7. Khi render hoàn tất, chọn nơi lưu tệp MP4.

## Giới hạn cần biết
- Bản hiện tại là Desktop Client V1, chưa phải trình dựng video nhiều track.
- Chưa tích hợp nhà cung cấp AI Music/Image/Video; người dùng tải tài nguyên có quyền sử dụng lên.
- Tác vụ render MVP chạy tiến trình nền trong Backend; phù hợp thử nghiệm ít người dùng. Chưa triển khai hàng đợi Redis/Celery.
- Chưa có đăng nhập người dùng/role; API Key là cơ chế bảo vệ tối thiểu cho MVP. Không mở Backend trực tiếp ra Internet nếu chưa đặt HTTPS, firewall, giới hạn IP, secrets mạnh và lớp xác thực phù hợp.
- Việc render phụ thuộc codec/build FFmpeg trên máy chủ. Desktop không cần cài FFmpeg nếu chỉ kết nối cloud.
