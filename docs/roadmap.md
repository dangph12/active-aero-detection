# Lộ trình nghiên cứu & triển khai — Phát hiện Active Aero (X-mode)

## Giai đoạn 1 — Thu thập và kiểm tra dữ liệu (đã xong)
**Mục tiêu:** Hiểu rõ dữ liệu đang có trước khi thiết kế thuật toán phát hiện.
- Thu thập telemetry xe từ OpenF1 cho chặng Silverstone 2026.
- Thu thập dữ liệu vị trí (`location`) của tất cả các xe.
- Thu thập metadata của vòng đua (`lap`) và phiên chạy (`session`).
- Kiểm tra mốc thời gian, tần số lấy mẫu và các giá trị bị thiếu.
- Xác định các tín hiệu có sẵn và giới hạn của từng tín hiệu.

**Đầu ra:** Báo cáo kiểm kê và đánh giá chất lượng dữ liệu.

## Giai đoạn 2 — Động lực học và mô hình khí động học (đã xong)
**Mục tiêu:** Hiểu dấu hiệu đặc trưng của X-mode trên dữ liệu telemetry.
- Nghiên cứu động lực học theo phương dọc của xe đua.
- Tìm hiểu lực cản khí động học và đại lượng `CdA`.
- Thiết lập giả định hệ số cản cho Z-mode và X-mode.
- Ước lượng độ chênh lệch gia tốc kỳ vọng theo các dải tốc độ.
- Tính đến công suất động cơ, công suất điện, lực cản lăn và độ dốc đường đua.
- Phân tích độ nhạy theo `ΔCd`.

**Đầu ra:** Mô hình gia tốc vật lý và tín hiệu X-mode kỳ vọng.

## Giai đoạn 3 — Phân tích phần dư và khả năng nhận diện (đã xong)
**Mục tiêu:** Xác định xem X-mode có tách biệt được khỏi các thay đổi gia tốc khác hay không.
- Tính gia tốc dọc quan sát được từ dữ liệu thực tế.
- Xây dựng đường cơ sở gia tốc dự đoán ở trạng thái Z-mode.
- Phân tích phân phối phần dư (residual).
- Đo mức nhiễu phần dư bên ngoài các vùng mở cánh.
- Khảo sát ảnh hưởng khi ước lượng sai hệ số `k_Z`.
- So sánh phương pháp ngưỡng phần dư tuyệt đối với phát hiện điểm chuyển (change-point detection).
- Khảo sát các yếu tố gây nhiễu như núp gió (tow), gió ngoài trời và thay đổi công suất.

**Đầu ra:** Đánh giá khả năng nhận diện và đề xuất tín hiệu phát hiện ứng viên.

## Giai đoạn 4 — Xử lý tín hiệu (đã xong)
**Mục tiêu:** Tiền xử lý telemetry để phát hiện tin cậy trong vòng 2 giây.
- Xử lý mốc thời gian lấy mẫu không đều.
- Khảo sát các phương pháp lấy đạo hàm số.
- So sánh các bộ lọc nhân quả (causal filter).
- Đánh giá bộ lọc Savitzky-Golay.
- Định lượng độ trễ lọc và mức độ giảm nhiễu.
- Nghiên cứu mặt nạ loại trừ lúc chuyển số, phanh, độ cong / gia tốc ngang (`a_lat`) và Safety Car / VSC.

**Đầu ra:** Đặc tả tiền xử lý dữ liệu telemetry.

## Giai đoạn 5 — Thuật toán phát hiện và máy trạng thái (đã xong)
**Mục tiêu:** Thiết kế bộ phát hiện tất định (deterministic detector).
- Định nghĩa điều kiện và ngưỡng phát hiện kết hợp phần dư chuẩn hóa theo từng xe và tích lũy bước nhảy (CUSUM).
- Nghiên cứu phát hiện điểm chuyển (change-point detection) kháng sai lệch nền `k_Z`.
- Triển khai 3 trạng thái: `Z_CONFIRMED`, `X_CONFIRMED`, `UNKNOWN`.
- Xây dựng quy tắc chuyển trạng thái, độ trễ chống rung (hysteresis) và cờ bảo vệ trước núp gió gần (`interval_s`) / cắt điện cuối đoạn thẳng (`v ≥ 290 km/h`).
- Xử lý các mẫu bị che (masked samples) và khởi tạo lại ở ranh giới vòng đua.
- Tách riêng chế độ phát hiện tự do (unconstrained) và có ràng buộc vùng FIA (zone-constrained).

**Đầu ra:** Đặc tả thuật toán phát hiện.

## Giai đoạn 6 — Kiểm chứng trên dữ liệu mô phỏng (V0) (đã xong)
**Mục tiêu:** Kiểm tra xem thuật toán có hoạt động đúng trong điều kiện kiểm soát được hay không.
- Tạo các quỹ đạo mô phỏng cho Z-mode và X-mode kèm nhiễu lượng tử hóa tốc độ số nguyên `km/h` ở tần số lấy mẫu không đều (`~3.7–4 Hz`).
- Quét `Δk` (và `ΔCd`) qua các khoảng giá trị hợp lý.
- Mô phỏng đường cong giảm công suất điện ERS (`C5.2.8`), superclipping và độ trễ cơ cấu đóng mở cánh (`≤ 400 ms`).
- Mô phỏng gió, núp gió và độ dốc đường đua.
- Thử nghiệm trường hợp tham số khí động học bị sai lệch.
- Đưa vào các mẫu đối chứng âm (không bao giờ bật X-mode).
- Đo tỉ lệ báo nhầm (false positive), bỏ sót (missed detection) và độ trễ.

**Đầu ra:** Báo cáo kiểm chứng mô phỏng (V0).

## Giai đoạn 7 — Kiểm chứng trên telemetry thực tế (V1) (đã xong)
**Mục tiêu:** Đánh giá hành vi bộ phát hiện so với ràng buộc không gian của FIA.
- Chạy phát hiện tự do (không ràng buộc vùng) trước.
- So sánh các khoảng phát hiện được với vùng kích hoạt của FIA.
- Đo tỉ lệ nằm trong vùng cho phép và tỉ lệ báo ngoài vùng.
- Đánh giá trên nhiều đường đua khác nhau (thêm 2–3 chặng tương phản: đoạn thẳng dài như Monza/Baku/Spa, đoạn thẳng ngắn/nhiều cua như Hungary/Singapore/Zandvoort, và đường đua nhiều dốc) theo cấu hình riêng của từng chặng (`Doc 6` Circuit Map, `Doc 7` Power Unit Info).
- Đối chiếu phiên bản luật FIA (Section B & Section C Issue) có hiệu lực ngay trước mỗi chặng đua mới (đường cong trần ERS `C5.2.8`, quy tắc Overtake/Low Grip); tham số hóa theo `meeting_key` nếu khác với Issue 19 (Silverstone).
- Phân tích các lần phát hiện bất thường và các khoảng bị bỏ sót.

**Đầu ra:** Báo cáo mức độ phù hợp với vùng FIA (V1).

## Giai đoạn 8 — Giao diện demo & trải nghiệm trực quan (Web Replay) (đã xong)
**Mục tiêu:** Cho phép cả người không theo dõi F1 bấm **"Bắt đầu"** để cảm nhận trực quan trạng thái Active Aero trên dữ liệu đua thật, đồng thời hỗ trợ soi timeline cho bước kiểm chứng video.
- Lưu kết quả phát hiện (`Z_CONFIRMED`, `X_CONFIRMED`, `UNKNOWN`, lý do che mẫu và phần dư) vào PostgreSQL.
- Xây dựng REST API trong `web/server/api/` cấp dữ liệu replay trọn gói theo từng vòng đua.
- Dựng trang replay duy nhất tại `web/app/pages/index.vue` theo [ui-guidelines.md](ui-guidelines.md): nút **"Bắt đầu"**, thanh tua, bản đồ đường đua SVG, thẻ trạng thái cánh gió và timeline telemetry đồng bộ 60fps.
- Thu thập phản hồi sớm từ người xem để tinh chỉnh cách truyền đạt và hiển thị trạng thái `UNKNOWN`.
- *(Mở rộng AI — Admin Dashboard)* Cho phép Admin tải lên PDF tài liệu FIA (`Doc 6` Circuit Map, `Doc 7` Power Unit Info, Section B/C Issue) để LLM trích xuất tự động ra cấu hình đường đua dạng JSON (`straight_zones`, `power_unit_windows`, giới hạn ERS), kiểm tra schema và chờ Admin duyệt trước khi lưu vào PostgreSQL.
- *(Mở rộng AI — Giải thích kết quả)* Tích hợp LLM diễn giải các đoạn phát hiện bất thường và khoảng `UNKNOWN` (ví dụ `CLOSE_TOW`, `SUPERCLIP_GUARD`, mặt nạ độ cong/chuyển số) bằng ngôn ngữ tự nhiên cho người xem không rành F1.

**Đầu ra:** Bản demo Web Replay chạy trên dữ liệu thực tế.

## Giai đoạn 9 — Kiểm chứng độc lập bằng video (V1b)
**Mục tiêu:** Đối chiếu kết quả phát hiện X-mode với các sự kiện mở cánh được xác nhận độc lập.
- Thu thập video từ camera gắn trên xe (onboard).
- Gắn nhãn thủ công thời điểm mở cánh.
- Đồng bộ video và telemetry độc lập với phần dư gia tốc (có thể đối chiếu trực quan bằng trang Web Replay ở Giai đoạn 8).
- So sánh thời điểm dự đoán với thời điểm quan sát thực tế.
- Đánh giá độ trễ phát hiện và độ chính xác theo từng sự kiện.
- Báo cáo sai số đồng bộ và cỡ mẫu.

**Đầu ra:** Báo cáo đánh giá đối chiếu thực tế (V1b).

## Giai đoạn 10 — Đánh giá hiệu năng và phân tích độ nhạy
**Mục tiêu:** Kết luận bộ phát hiện có đạt các yêu cầu đề ra hay không.
- Đánh giá mục tiêu độ trễ tối đa 2 giây.
- Đo precision, recall và tỉ lệ báo nhầm (false-positive rate).
- Đánh giá hiệu năng theo từng dải tốc độ.
- Phân tích độ nhạy theo `ΔCd` và các ngưỡng phát hiện.
- Định lượng các khoảng `UNKNOWN` và khoảng không thể đánh giá.
- Ghi nhận rõ các giới hạn vận hành.

**Đầu ra:** Báo cáo tổng kết hiệu năng và giới hạn hệ thống.

## Tổng quan các giai đoạn

| Giai đoạn | Trọng tâm | Đầu ra | Trạng thái |
| --- | --- | --- | --- |
| 1 | Dữ liệu | Kiểm kê dữ liệu | Đã xong |
| 2 | Vật lý | Mô hình gia tốc | Đã xong |
| 3 | Khả năng nhận diện | Đánh giá tính khả thi | Đã xong |
| 4 | Xử lý tín hiệu | Đặc tả tiền xử lý | Đã xong |
| 5 | Thuật toán | Thiết kế bộ phát hiện | Đã xong |
| 6 | Kiểm thử mô phỏng | V0 | Đã xong |
| 7 | Đối chiếu vùng FIA | V1 | Đã xong |
| 8 | Giao diện demo (Web Replay) | Demo trực quan & thu thập góp ý | Đã xong |
| 9 | Đối chiếu video thực tế | V1b | Chưa làm |
| 10 | Hiệu năng | Đánh giá tổng kết | Chưa làm |
