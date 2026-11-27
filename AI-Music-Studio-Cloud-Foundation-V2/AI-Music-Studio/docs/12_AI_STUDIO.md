# AI Studio — quy trình 4 bước

| Bước | Việc làm | Dịch vụ thật (khi có key) | Chế độ thử (không có key) |
|---|---|---|---|
| 1. Xu hướng và dự án | Đo độ hot của 6 thể loại (Vinahouse, Lofi Chill, Ballad, Rap / Hip-hop, EDM, V-Pop): tổng lượt xem của các video đăng trong 30 ngày gần nhất. Tự chọn thể loại hot nhất, hoặc dùng thể loại bạn chọn. Sau đó viết định hướng bài mới | YouTube Data API + Claude | Số liệu mẫu (thay đổi mỗi ngày) + quy tắc có sẵn |
| 2. Nhạc AI | Bài nhạc không lời, mô tả theo gu giới trẻ với bass nặng; rồi xử lý: tăng bass (`BASS_BOOST_DB`), nén tiếng, chặn đỉnh, nâng độ lớn lên mức club (`TARGET_LUFS`), xuất MP3 320 kbps | ElevenLabs Music | Nhịp mẫu có sub-bass kiểu 808, có đoạn dâng (build) và đoạn bùng nổ (drop) |
| 3. Cảnh phố | Tìm trên **Pexels và Pixabay** (đều miễn phí, được dùng thương mại; Pixabay chỉ lấy cảnh quay thật). Chấm điểm độ chân thật (cảnh ngoài phố, Full HD, độ dài hợp lý; loại hoạt hình, 3D, studio), chọn 6 cảnh cùng thành phố (`STREET_CLIPS`), mỗi cảnh dài đúng 4 ô nhịp của bài (khoảng 4–10 giây) nên chuyển cảnh rơi đúng nhịp | Pexels / Pixabay | Nền chuyển động tự tạo |
| 4. Xuất và duyệt | Chỉnh màu cảnh nền, phủ sóng nhạc theo kiểu đã chọn, tên bài, tên thành phố, mờ dần 1 giây ở đầu video | FFmpeg | như bên trái |

**Kiểu sóng nhạc** (chọn ở bước 4):
- **Vòng tròn 7 màu** (mặc định, theo video hướng dẫn): vòng sóng cầu vồng nhảy theo nhạc quanh một khung tròn nhìn vào cảnh phố, đổi màu liên tục; tên bài bên dưới; sóng cột trắng dưới cùng.
- **Trình phát nhạc** (theo mẫu 2): tên bài góc trái, đường nhịp tim trắng ở giữa có nút tạm dừng, thanh kính mờ dưới cùng hiện sóng âm cả bài và vạch chạy theo bài.
- **Đường sáng giữa** (theo mẫu 1): sóng mảnh đối xứng dọc vệt sáng neon, đĩa nhạc phát sáng quay ở giữa, hạt sáng bay ra.
- Các kiểu cũ: Cột neon cầu vồng, Cột neon phản chiếu, Sóng neon.

**Lưu ý quota YouTube:** quét đủ 6 thể loại tốn khoảng 600 trên 10.000 đơn vị miễn phí mỗi ngày (khoảng 16 lần quét/ngày). Chọn sẵn một thể loại thì chỉ tốn khoảng 100 đơn vị.

Nút **Chạy tự động cả 4 bước** chạy hết quy trình mà không cần thao tác. Có thể gọi cùng chức năng qua API: `POST /api/studio/auto {"region":"VN","aspect":"16:9"}`, rồi theo dõi bằng `GET /api/studio/projects/{id}`. Đây là nền tảng để sau này hẹn giờ tự động.

## Lấy API key (thêm vào file `.env` cạnh `start-backend.bat`, rồi khởi động lại Backend)

```
YOUTUBE_API_KEY=...
ANTHROPIC_API_KEY=...
ELEVENLABS_API_KEY=...
PEXELS_API_KEY=...
```

1. **Pixabay (miễn phí, khuyên dùng):** đăng nhập pixabay.com, mở pixabay.com/api/docs, key nằm ở mục "Parameters". Giới hạn 100 yêu cầu/phút; phần mềm tự lưu kết quả tìm kiếm 24 giờ theo điều khoản của Pixabay. **Pexels** hiện đang tạm dừng cấp key mới (tháng 11/2026); ai đã có key thì vẫn dùng được.
   - **Pexels:** đăng ký tại pexels.com → mục API → "Your API Key". Video được dùng thương mại, không bắt buộc ghi nguồn.
2. **YouTube Data API v3 (miễn phí, mặc định 10.000 đơn vị/ngày):** vào console.cloud.google.com → tạo project → bật "YouTube Data API v3" → Credentials → Create API key.
3. **Claude (trả phí theo lượng dùng):** vào platform.claude.com → API Keys. Mỗi lần viết định hướng tốn rất ít.
4. **ElevenLabs Music (trả phí):** vào elevenlabs.io → Profile → API Keys. Cần gói trả phí để tạo nhạc qua API và để dùng thương mại; hãy xem bảng giá và điều khoản thương mại trên trang của họ. Độ dài bài đặt bằng `MUSIC_LENGTH_SECONDS` (mặc định 120 giây); bài càng dài càng tốn.

Key nào để trống thì chỉ bước đó chạy ở chế độ thử. Thanh trên cùng của Desktop hiện bước nào đang "thử" và bước nào đang dùng dịch vụ thật.

## Lưu ý
- Nhạc được tạo mới, chỉ lấy cảm hứng từ thể loại, nhịp và cảm xúc; không sao chép giai điệu, lời hay tên nghệ sĩ.
- TikTok không có API công khai để lấy danh sách xu hướng, nên nguồn xu hướng hiện là YouTube Trending.
- Thành phố đã dùng được ghi lại, nên các bài sau sẽ chọn thành phố khác.
