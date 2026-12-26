# Triển khai bản demo AI Focus Group

Bản demo này dành cho một nhóm người được mời dùng thử. Mọi người dùng chung mật khẩu
và có thể thấy lịch sử, dự án, báo cáo của nhau. Chỉ dùng dữ liệu mẫu hoặc công khai;
không tải tài liệu bí mật hay dữ liệu cá nhân của khách hàng. Kết quả từ persona giả
lập dùng để khám phá giả thuyết, không thay cho khảo sát người thật.

## Chuẩn bị

Máy triển khai cần Docker Compose, đủ tài nguyên để chạy Ollama `qwen2.5:3b`,
truy cập được Gemini và Zep Cloud. Docker chưa được cài trong môi trường phát
triển của repo này nên image cần được xây và thử trên máy triển khai.

1. Sao chép `.env.demo.example` thành `.env.demo`. Điền `LLM_API_KEY`,
   `ZEP_API_KEY`, một model Gemini hiện có với key của bạn, và
   `DEMO_PASSWORD` ngẫu nhiên từ 16 ký tự trở lên. Không đưa file này vào git.
2. Chạy tại thư mục gốc:

   ```sh
   docker compose --env-file .env.demo -f compose.demo.yml up -d --build
   docker compose --env-file .env.demo -f compose.demo.yml exec ollama ollama pull qwen2.5:3b
   docker compose --env-file .env.demo -f compose.demo.yml ps
   ```

3. Kiểm tra `http://localhost:8080/health/ready` trả `{"status":"ready"}`;
   nếu 503, kiểm tra Ollama và model đã tải. Mở `http://localhost:8080` trên
   máy chủ. Trình duyệt sẽ hỏi tài khoản:
   tên đăng nhập `demo`, mật khẩu là `DEMO_PASSWORD`. Nếu đổi `DEMO_PORT`, dùng
   cổng tương ứng. Kiểm tra `/health`, sau đó chạy một phiên từ nhập sản phẩm
   đến kết thúc báo cáo. Lần đầu Ollama tải model và chạy trên CPU có thể lâu.

Frontend đã được build thành file tĩnh và backend chạy bằng Uvicorn WSGI adapter
với **một worker**. Đây là điều kiện quan trọng vì tiến trình mô phỏng và trạng
thái các job hiện được giữ trong bộ nhớ của worker. Dữ liệu dự án, mô phỏng,
báo cáo và quota lưu trong volume `demo_uploads`; model Ollama trong
`ollama_models`. Sao lưu các volume này nếu cần giữ kết quả. Không dùng
`docker compose down -v` khi cần giữ dữ liệu.

## Cho người ngoài truy cập bằng HTTPS

Trỏ DNS của tên miền demo về máy chủ, mở cổng 80 và 443, đặt `DEMO_DOMAIN`
trong `.env.demo`. Sau khi công bố mã nguồn tương ứng của phiên bản đang chạy,
đặt `DEMO_SOURCE_URL` tới mã nguồn đó để hiện liên kết trên trang chủ. Chạy:

```sh
docker compose --env-file .env.demo -f compose.demo.yml --profile public up -d --build
```

Caddy lấy chứng chỉ HTTPS tự động cho tên miền hợp lệ. Cổng 8080 của ứng dụng
chỉ bind vào `127.0.0.1`; người dùng Internet đi qua HTTPS ở cổng 443.
Không mở trực tiếp cổng 8080 ra Internet vì HTTP Basic truyền thông tin
đăng nhập qua kết nối đó. Không dùng DNS/IP riêng với profile `public` nếu
không có chứng chỉ HTTPS hợp lệ.

Giới hạn mặc định: tối đa 10 dự án đã lưu và 60 lệnh có thể tiêu tốn dịch vụ
AI mỗi ngày (UTC), điều chỉnh bằng `DEMO_MAX_PROJECTS` và
`DEMO_MAX_JOBS_PER_DAY`. Các giới hạn này áp dụng chung cho toàn bộ bản demo;
chỉ một phiên mô phỏng chạy tại một thời điểm để bảo vệ Ollama;
đổi mật khẩu khi kết thúc đợt mời dùng thử. Tác vụ bị lỗi vẫn tính vào quota
để tránh lặp yêu cầu vô hạn.

## Kiểm tra nhanh và giới hạn hiện tại

- `GET /health` trả trạng thái tiến trình; `GET /health/ready` chỉ kiểm tra
  model Ollama có sẵn. Chúng không chứng minh Gemini và Zep đã sẵn sàng. Chạy
  một ca thực tế trước khi gửi link.
- Các API cần mật khẩu; request ghi từ frontend có `X-Demo-Request`. API không
  bật CORS trong chế độ demo. Đã giới hạn upload toàn request ở 12 MB.
- Các tác vụ chạy nền phụ thuộc vào tiến trình app. Khi deploy lại hoặc restart
  giữa lúc chạy, tác vụ đang chạy có thể cần khởi tạo lại. Chỉ deploy khi
  không có phiên đang hoạt động.
- Chưa có tài khoản riêng, phân quyền theo dự án, đo độ chính xác bằng dữ liệu
  khảo sát thật, hoặc hạ tầng hàng đợi job nhiều worker. Muốn mở dịch vụ SaaS
  công khai cần bổ sung các phần này và kiểm tra điều kiện AGPL-3.0.
