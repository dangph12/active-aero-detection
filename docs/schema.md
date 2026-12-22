# Danh sách các bảng cơ sở dữ liệu

Chi tiết cột, kiểu dữ liệu và khóa ngoại nằm tại [schema.sql](schema.sql).

- `meetings`: Lưu thông tin tổng quan của từng chặng đua (tên chặng, đường đua, quốc gia, thời gian).
- `pipeline_runs`: Ghi lại lịch sử các lần chạy ETL cùng trạng thái và bộ đếm bản ghi đầu vào/lọc sạch.
- `admin_jobs`: Hàng đợi tác vụ quản trị riêng cho ETL và detector, bao gồm trạng thái, tiến độ, kết quả và lỗi; được tạo bằng migration Drizzle trong `web/`.
- `sessions`: Lưu thông tin từng phiên chạy trong chặng (Sprint, Race, múi giờ) và lần nạp dữ liệu mới nhất.
- `session_drivers`: Danh sách các tay đua và đội đua tham gia trong từng phiên chạy.
- `straight_configurations`: Lưu cấu hình chiều dài vòng đua và nguồn bản đồ FIA cho các vùng mở cánh của chặng.
- `straight_zones`: Khai báo các vùng kích hoạt Straight Mode (`A1–A4`) kèm khoảng cách sau góc cua ở chế độ bám thường và bám thấp.
- `power_unit_configurations`: Lưu giới hạn năng lượng nạp pin, tốc độ giảm công suất và mốc Overtake theo tài liệu FIA Document 7 của chặng.
- `power_unit_windows`: Lưu các khoảng quãng đường (mét) áp dụng ngoại lệ công suất điện trên vòng đua (như trần 250 kW, cắt nhanh 350 kW, reset MGU-K).
- `circuit_points`: Chuỗi tọa độ `(x, y)` tạo thành đường tâm khép kín của đường đua.
- `circuit_corners`: Tọa độ `(x, y)` của từng góc cua được đánh số trên đường đua.
- `straight_coordinates`: Tọa độ `(x, y)` đã quy đổi trên bản đồ đường đua cho điểm kích hoạt của từng vùng mở cánh.
- `car_data`: Dữ liệu telemetry vận hành xe theo thời gian gồm vòng tua, tốc độ, chân ga, phanh và cấp số.
- `location`: Chuỗi tọa độ không gian `(x, y, z)` theo thời gian của từng xe trên đường đua.
- `laps`: Metadata từng vòng đua của mỗi tay đua gồm thời điểm xuất phát vòng, thời gian vòng, các sector và tốc độ qua cổng đo.
- `weather`: Dữ liệu thời tiết đường đua theo thời gian gồm nhiệt độ không khí, nhiệt độ mặt đường, áp suất, độ ẩm, gió và mưa.
- `race_control`: Nhật ký thông báo điều hành chặng đua như cờ hiệu, Safety Car/VSC và trạng thái bật/tắt Overtake.
- `intervals`: Khoảng cách thời gian (hoặc số vòng bị bắt) giữa mỗi xe với xe dẫn đầu và xe chạy ngay phía trước.
- `stints`: Thông tin các lượt chạy lốp của từng tay đua gồm vòng bắt đầu, vòng kết thúc, hợp chất lốp và tuổi lốp.
