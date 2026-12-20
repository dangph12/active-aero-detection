# Quy chuẩn Giao diện — Active Aero Replay (`web/`)

Tài liệu này quy định các nguyên tắc và giải pháp có sẵn dùng cho **Giai đoạn 8** trong [roadmap.md](roadmap.md), hướng tới trải nghiệm trực quan để **người không theo dõi F1** chỉ cần bấm **"Bắt đầu"** là cảm nhận được cách cánh gió chủ động (Active Aero) hoạt động.

---

## 1. Mục tiêu trải nghiệm (Non-F1 First)

- **Một trang duy nhất, không cần cuộn:** mọi yếu tố chính nằm gọn trong 1 khung hình (desktop).
- **Chạy được ngay sau 1 cú bấm:** mặc định chọn sẵn 1 vòng đua tiêu biểu (đường thoáng, đủ 4 vùng mở cánh) để người xem bấm **"Bắt đầu"** là xe chạy ngay, không bắt chọn trước từ 52 vòng × 22 xe.
- **Tránh quá tải kiểu màn hình kỹ thuật (MultiViewer):** không hiện bảng xếp hạng 20 dòng đầy cột gap/sector/stint mặc định; **bản đồ đường đua hiện đủ đoàn xe** để giữ không khí đua thật và giải thích trực quan pha núp gió, còn thẻ trạng thái & biểu đồ timeline chỉ tập trung sâu vào **1 xe đang chọn (focus car)**.
- **Ngôn ngữ đời thường ở lớp ngoài:** giải thích trạng thái bằng hành vi vật lý dễ hiểu thay vì thuật ngữ chuyên môn (`k_Z`, `CUSUM`, `residual`, `C5.2.8` được gom vào mục bật/tắt *"Chi tiết kỹ thuật"*).

---

## 2. Stack & Giải pháp có sẵn (ưu tiên không tự viết lại)

Dựa trên các gói đã cài trong [web/package.json](../web/package.json):

| Hạng mục | Giải pháp chuẩn | Ghi chú triển khai |
| --- | --- | --- |
| UI Component & Layout | `@nuxt/ui` v4 (đã cài) | Dùng `UButton`, `USlider`, `USelectMenu`, `UBadge`, `UCard`, `UTooltip`, `USwitch`; không tự viết lại control cơ bản. |
| Kiểu chữ số động | Tailwind CSS v4 (`tabular-nums`) | Bắt buộc dùng `tabular-nums` cho tốc độ (`km/h`), gia tốc và đồng hồ vòng đua để tránh giật chữ khi số nhảy 60fps. |
| Biểu đồ Timeline Telemetry | `echarts` (`vue-echarts`) hoặc `uPlot` | Dùng `markArea` để tô nền dải `X_CONFIRMED` / `UNKNOWN` và con trỏ dọc đồng bộ thời gian phát. |
| Bản đồ đường đua | SVG thuần từ `circuit_points` | Vẽ `<path>` đường đua + tô sáng 4 đoạn `straight_coordinates`; không dùng thư viện GIS nặng (tọa độ OpenF1 là hệ phẳng cục bộ). |
| Vòng lặp phát mượt 60fps | `@vueuse/core` (`useRafFn`) | Nội suy tuyến tính vị trí `(x, y)` và tốc độ giữa các mốc telemetry `~4 Hz` ngay trên trình duyệt. |
| Validate tham số API | `zod` (đã cài) | Kiểm tra `sessionKey`, `driverNumber`, `lapNumber` ở `web/server/api/`. |

---

## 3. Quy ước màu sắc & trạng thái nhất quán

Dùng thống nhất **3 màu ngữ nghĩa cố định** xuyên suốt từ bản đồ đường đua → thẻ trạng thái → dải nền biểu đồ timeline:

| Trạng thái bộ phát hiện | Màu chuẩn (`@nuxt/ui` / Tailwind) | Nhãn cho người mới | Ý nghĩa hiển thị |
| --- | --- | --- | --- |
| `X_CONFIRMED` | Xanh ngọc (`emerald-400`) | **Cánh mở — Tăng tốc đoạn thẳng** | Cánh gió mở phẳng giảm lực cản, xe vọt tốc độ rõ rệt. |
| `Z_CONFIRMED` | Xám / Xanh trầm (`slate-400` / `sky-400`) | **Cánh đóng — Bám cua** | Cánh gió đóng để tạo lực ép giữ xe bám mặt đường. |
| `UNKNOWN` | Vàng hổ phách (`amber-400`) | **Chưa đủ cơ sở kết luận** | Kèm lý do ngắn từ bộ lọc: *đang phanh / ôm cua / chuyển số / núp gió gần / cắt điện*. |

- **Màu biểu tượng xe:** đọc trực tiếp từ cột `team_colour` trong bảng `session_drivers` (không hardcode mã màu từng đội).

---

## 4. Bố cục 3 khối tối giản (`web/app/pages/index.vue`)

1. **Thanh điều khiển trên cùng:**
   - Nút **"Bắt đầu / Tạm dừng"** nổi bật, chọn tốc độ phát (`0.5×`, `1×`, `2×`), thanh tua vòng đua (`USlider`).
   - Bộ chọn nhanh vòng / tay đua (đã nạp sẵn giá trị mặc định) + nút gạt *"Chi tiết kỹ thuật"*.
2. **Khối trực quan trung tâm (2 cột):**
   - **Bản đồ đường đua (SVG — đủ đoàn xe):** đường viền sân đua, tô nổi các đoạn thẳng được phép mở cánh (`A1–A4`) và toàn bộ các xe đang chạy cùng thời điểm:
     - **Xe đang theo dõi (`focus car`):** chấm to, có vòng phát sáng đổi màu theo trạng thái `X/Z/UNKNOWN`.
     - **Các xe khác trên sân:** chấm nhỏ theo `team_colour` (ẩn nhãn tên khi ở xa để tránh rối); xe chạy ngay phía trước trong khoảng núp gió (`≤ 1.2 s`) được nhấn nhẹ để người xem thấy rõ lý do trạng thái `UNKNOWN (núp gió)`.
     - Bấm trực tiếp vào chấm xe nào trên bản đồ sẽ chuyển góc nhìn theo dõi sang xe đó.
   - **Thẻ trạng thái cánh gió (của xe đang chọn):** biểu tượng đóng/mở cánh cỡ lớn, tốc độ hiện tại (`km/h`), thanh ga/phanh đơn giản và 1 câu giải thích ngắn chuyện gì đang diễn ra với chiếc xe.
3. **Khối Timeline Telemetry (phía dưới — của xe đang chọn):**
   - Biểu đồ tốc độ (`km/h`) theo thời gian của cả vòng đua, nền tô màu theo 3 trạng thái Active Aero và đường con trỏ dọc di chuyển đồng bộ với xe trên bản đồ.
   - Khi bật *"Chi tiết kỹ thuật"*: hiện thêm đường phần dư gia tốc `r(t)`, ranh giới vùng FIA và cờ nhiễu (`interval_s`, `a_lat`, `in_pu_cut`).

*(Bố cục này là phương án mặc định ban đầu — sẽ rà soát và tinh chỉnh lại bằng giao diện dựng thực tế ở Giai đoạn 8.)*

---

## 5. Hợp đồng dữ liệu Replay (Backend → Frontend)

- **Không dùng WebSocket cho chế độ xem lại:** dùng 1 endpoint REST gọn trong `web/server/api/` (ví dụ `GET /api/replay?sessionKey=...&driverNumber=...&lapNumber=...`):
  - Trả về: polyline đường đua + vùng `A1–A4`, chuỗi telemetry chi tiết của xe đang chọn (`t`, `x`, `y`, `speed`, `throttle`, `brake`, `state`, `maskReason`, `residual`), và quỹ đạo rút gọn `(t, x, y)` của các xe còn lại trong cùng khung thời gian vòng đua để vẽ bối cảnh đoàn xe trên bản đồ.
  - Toàn bộ phát / tạm dừng / tua / đổi tốc độ xử lý **100% ở phía client** để phản hồi tức thì và không tạo tải lên PostgreSQL.
