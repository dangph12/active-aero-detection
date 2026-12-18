# Giai đoạn 2 — Công thức Động lực học & Mô hình Khí động học (X-mode)

Tài liệu này tổng hợp các công thức vật lý cốt lõi của **Giai đoạn 2** trong [roadmap.md](roadmap.md), nhằm mô hình hóa gia tốc dọc của xe F1 2026, định lượng dấu hiệu đặc trưng khi cánh gió chủ động chuyển từ **Z-mode** (cánh đóng, lực ép cao) sang **X-mode** (cánh mở, lực cản thấp), đồng thời ghi nhận rõ các giới hạn nhận dạng và nguồn nhiễu thực tế.

---

## 1. Quy ước ký hiệu và đơn vị

Mọi tính toán vật lý sử dụng hệ đơn vị **SI**:

| Ký hiệu | Ý nghĩa | Đơn vị |
| --- | --- | --- |
| `v` | Tốc độ xe theo mặt đất (`v = v_kmh / 3.6`) | m/s |
| `a` | Gia tốc dọc của xe (`a = dv / dt`) | m/s² |
| `m` | Tổng khối lượng xe (xe + tay đua + nhiên liệu, giảm dần theo vòng đua) | kg |
| `m_eff` | Khối lượng hiệu dụng có tính quán tính quay (`m_eff = m × (1 + ε_r)`) | kg |
| `ρ` | Mật độ không khí | kg/m³ |
| `Cd` | Hệ số cản khí động học (drag coefficient) | không thứ nguyên |
| `CL` | Hệ số lực ép xuống (downforce / lift coefficient) | không thứ nguyên |
| `Cd_eff` | Hệ số cản hiệu dụng gồm cả phần cản lăn do downforce (`Cd + C_rr × CL`) | không thứ nguyên |
| `A` | Diện tích mặt cắt ngang của xe (frontal area) | m² |
| `CdA` | Diện tích cản hiệu dụng (`Cd × A`) | m² |
| `k` | Hệ số cản gộp chuẩn hóa theo khối lượng hiệu dụng (`ρ × Cd_eff × A / (2 × m_eff)`) | m⁻¹ |
| `s_tow` | Hệ số giảm lực cản do núp gió xe trước (`s_tow(gap) ∈ [0, ~0.30]`) | không thứ nguyên |
| `P_ICE` | Công suất động cơ đốt trong | W |
| `P_ERS` | Công suất hệ thống điện (MGU-K) | W |
| `η` | Hiệu suất hệ truyền động (drivetrain efficiency) | không thứ nguyên |
| `C_rr` | Hệ số cản lăn của lốp | không thứ nguyên |
| `θ` | Góc dốc mặt đường (`θ > 0` khi lên dốc) | rad |
| `v_w` | Gió dọc chiếu theo hướng chạy (`v_w > 0` là gió ngược / headwind, `v_w < 0` là gió xuôi / tailwind) | m/s |
| `g` | Gia tốc trọng trường (`9.81`) | m/s² |

---

## 2. Động lực học theo phương dọc

Trên đoạn thẳng, khi tay đua đạp ga toàn phần (không phanh), phương trình định luật II Newton theo phương dọc là:

```text
m_eff × a = F_drive - F_drag - F_roll - F_grade
```

Trong đó khối lượng hiệu dụng tính thêm quán tính quay của bánh xe và hệ truyền động:

```text
m_eff = m × (1 + ε_r),    với ε_r ≈ 0.03 – 0.05
```

Chia hai vế cho `m_eff`:

```text
a = (F_drive / m_eff) - (F_drag / m_eff) - (F_roll / m_eff) - (F_grade / m_eff)
```

> **Lưu ý về `m` và `m_eff`:**
> - Các lực không phụ thuộc khối lượng (`F_drive`, `F_drag`) chia trực tiếp cho `m_eff`.
> - Các lực tỉ lệ với trọng lượng (`F_grade` và phần trọng lượng của `F_roll`) có tử số chứa `m`, nên sau khi chia cho `m_eff` sẽ xuất hiện hệ số `m / m_eff = 1 / (1 + ε_r)` (nhỏ hơn 1 khoảng ~3–5%).
> - Khối lượng `m` giảm dần theo nhiên liệu tiêu thụ trong cuộc đua (~1.3–1.4 kg/vòng nếu xuất phát với ~70 kg nhiên liệu cho ~52 vòng Silverstone — *mức ~70 kg là mục tiêu thiết kế theo nguồn thứ cấp; luật 2026 không giới hạn khối lượng nhiên liệu mỗi chặng mà giới hạn lưu lượng năng lượng 3000 MJ/h, xem mục 10*), làm hệ số `k` trôi tăng nhẹ vài % từ đầu đến cuối chặng.

---

## 3. Phân tích từng thành phần lực

### 3.1. Lực kéo từ bộ động lực (`F_drive` — ICE + ERS 2026)

Công suất truyền tới bánh sau bằng tổng công suất động cơ đốt trong và mô-tơ điện nhân với hiệu suất truyền động:

```text
P_wheel(v, t) = η × (P_ICE(t) + P_ERS(v, t))
```

Theo Art. 5.20.2 (PU Technical Regulations, Issue 1), MGU-K được nối cơ khí cố định với trục khuỷu, nên công suất điện cũng đi qua hộp số như công suất ICE. Vì vậy dùng chung một hiệu suất truyền động `η` cho cả hai là hợp lý. *Cần kiểm tra thêm:* nếu trần 350 kW là công suất điện DC (như một số nguồn thứ cấp ghi) thì công suất cơ khí ra trục thấp hơn khoảng 5% do hiệu suất mô-tơ.

Ở vùng tốc độ trung bình–cao nơi xe bị giới hạn bởi công suất (*power-limited*, không còn trượt bánh hay chuyển số dày):

```text
F_drive(v, t) = P_wheel(v, t) / v

a_drive(v, t) = η × (P_ICE(t) + P_ERS(v, t)) / (m_eff × v)
```

> **Lưu ý quan trọng về thực tế F1 2026:**
> - `P_ICE(t)` **không hằng số** ở 400 kW: phụ thuộc giới hạn lưu lượng năng lượng nhiên liệu và vòng tua máy (RPM).
> - `P_ERS(v, t)` **không hằng số** và **không có kênh telemetry công khai**: phụ thuộc trạng thái pin (SoC), chiến lược xả điện (deploy), đường cong giảm công suất theo tốc độ (*ramp-down*, công thức bên dưới), Overtake Mode, và thu hồi điện ngay khi đang ga lớn (*harvest / superclip*) cuối đoạn thẳng.
> - Ở tốc độ thấp (`~150–200 km/h`), xe có thể còn bị giới hạn độ bám (*traction-limited*) hoặc đang chuyển số, nên công thức `P / v` không còn hợp lệ.

**Trần công suất ERS theo tốc độ (chế độ tiêu chuẩn, `v` tính bằng km/h):**

```text
P_ERS_max(v) = 350 kW                         nếu v ≤ 290
             = 350 − 5 × (v − 290)  kW        nếu 290 < v ≤ 340   (250 kW tại 310; 100 kW tại 340)
             = 100 − 20 × (v − 340) kW        nếu 340 < v ≤ 345
             = 0                              nếu v > 345
```

- **Overtake Mode** (xe cách xe trước ≤ 1 giây tại điểm detect): giữ `350 kW` tới ~337 km/h và về 0 ở ~355 km/h.
- Đây là **trần**, không phải giá trị thực: công suất thực còn thấp hơn khi pin cạn, khi đội chủ động cắt/thu hồi, hoặc khi FIA áp bản đồ riêng cho từng chặng (ví dụ Monaco). Quy định cũng đã được điều chỉnh giữa mùa 2026 (ví dụ giới hạn `350 kW` ở các vùng tăng tốc chính nhưng chỉ `250 kW` ở phần còn lại của vòng).
- Ramp-down là hàm **tất định của `v`** nên đưa được vào `a_Z_dự_đoán(v)`. Phần không mô hình hóa được là cắt/thu hồi theo chiến lược và việc Overtake Mode có bật hay không.
- *Nguồn: các bài tổng hợp công khai (xem mục 9), chưa đối chiếu trực tiếp văn bản FIA 2026 Technical Regulations.*
- **Mâu thuẫn giữa các nguồn thứ cấp (cần đọc thẳng điều khoản MGU-K trong Technical Regulations, được trích là Article 5.4.7):** có nguồn ghi công thức `1800 − 5 × v` (khớp đường cong trên: 350 kW tại 290 km/h), có nguồn ghi `1850 − 5 × v` (350 kW tại 300 km/h), và có nguồn ghi ramp-down tiêu chuẩn về 0 ở **355 km/h** thay vì 345 km/h. Kết quả `V_max` ICE+ERS ở mục 5 phụ thuộc trực tiếp vào điểm này.

---

### 3.2. Lực cản khí động học, `CdA` và núp gió (`slipstream / tow`)

Lực cản khí động học tỉ lệ với bình phương vận tốc tương đối của xe so với không khí (`v_air`), và bị suy giảm khi chạy sát sau xe khác:

```text
F_drag = 0.5 × ρ × (CdA) × (1 - s_tow(gap)) × v_air²
```

Trong đó:
- **Vận tốc không khí tương đối:** `v_air = v + v_w` (`v_w > 0` nếu gió ngược, `v_w < 0` nếu gió xuôi).
- **Hệ số núp gió `s_tow(gap)`:** khi chạy sát xe trước, lực cản có thể giảm **10% – 30%** tùy khoảng cách (`gap`), và sự suy giảm này **có đúng dạng `v²`** giống hệt tín hiệu X-mode. Nếu không tách riêng (ví dụ bằng khoảng cách từ OpenF1 `/v1/intervals`), núp gió sẽ gây báo nhầm nghiêm trọng hơn cả gió ngoài trời.
- **Lưu ý về `Cd` không hằng số:** trong thực tế `Cd` còn thay đổi theo độ cao gầm (*ride height*), độ chúc mũi (*pitch*) và góc gió ngang (*yaw*). Khi mở X-mode, downforce giảm làm gầm xe nâng lên, khiến `Cd` thay đổi ngoài quy luật `v²` thuần túy.

---

### 3.3. Lực cản lăn (`F_roll`) và đóng góp của `ΔCL`

Lực cản lăn tỉ lệ với tổng tải trọng thẳng đứng đè lên lốp (trọng lượng xe + lực ép downforce):

```text
F_roll = C_rr × (m × g × cos(θ) + 0.5 × ρ × (CL × A) × v²)
```

Chia cho `m_eff` (với `cos(θ) ≈ 1`):

```text
a_roll(v) ≈ (m / m_eff) × C_rr × g + [ (ρ × C_rr × CL × A) / (2 × m_eff) ] × v²
```

Do thành phần thứ hai cũng tỉ lệ với `v²`, ta gộp nhất quán vào hệ số cản hiệu dụng `Cd_eff`:

```text
Cd_eff = Cd + C_rr × CL
k      = (ρ × Cd_eff × A) / (2 × m_eff)
```

> **Lưu ý:**
> - Khi mở X-mode, cả `Cd` và `CL` đều giảm, nên `ΔCd_eff = ΔCd + C_rr × ΔCL`. Với giả định minh họa `CL × A ≈ 3 m²` và downforce giảm 30–40%, phần `C_rr × ΔCL` (với `C_rr ≈ 0.015`) đóng góp khoảng **0.07 – 0.09 m/s² ở 300 km/h** (~7–9% tín hiệu baseline). Phần này **đã nằm trong** `ΔCd_eff`, không cộng thêm: nếu `ΔCd_eff = 0.15` thì `ΔCd` thuần khí động học chỉ khoảng `0.14`.
> - Trong thực tế, `C_rr` không phải hằng số tuyệt đối mà phụ thuộc vào tốc độ, tải trọng và nhiệt độ lốp.

---

### 3.4. Lực do độ dốc đường đua (`F_grade`)

```text
F_grade = m × g × sin(θ)
a_grade = (m / m_eff) × g × sin(θ) ≈ (m / m_eff) × g × độ_dốc
```

Ví dụ: độ dốc 1% (`sin(θ) ≈ 0.01`) làm thay đổi gia tốc `≈ 0.094 m/s²` (lên dốc giảm gia tốc, xuống dốc tăng gia tốc).

---

## 4. Mô hình gia tốc đầy đủ & Tín hiệu X-mode kỳ vọng

Gộp tất cả các thành phần (trường hợp chạy độc lập `s_tow = 0`, không gió `v_w = 0`):

```text
a(v) = [ η × (P_ICE + P_ERS(v)) / (m_eff × v) ] - k × v² - (m / m_eff) × C_rr × g - (m / m_eff) × g × sin(θ)
```

Viết riêng cho hai trạng thái với hệ số gộp `k_Z` và `k_X`:

```text
k_Z = (ρ × Cd_eff_Z × A) / (2 × m_eff)    (Z-mode)
k_X = (ρ × Cd_eff_X × A) / (2 × m_eff)    (X-mode)
```

### Độ chênh lệch gia tốc lý thuyết khi bật X-mode (`Δa_X`)

**Giả sử** tại cùng vận tốc `v`, cùng độ dốc `θ`, cùng điều kiện gió/tow và **cùng công suất `P_wheel`**:

```text
Δa_X(v) = a_X(v) - a_Z(v)
        = (k_Z - k_X) × v²
        = Δk × v²
        = [ ρ × (ΔCd_eff × A) / (2 × m_eff) ] × v²
```

trong đó `Δk = k_Z - k_X > 0` và `ΔCd_eff = ΔCd + C_rr × ΔCL`.

### Ba cảnh báo vật lý quan trọng (khác biệt giữa lý thuyết và thực tế)

1. **Sự "triệt tiêu" của `P_wheel` chỉ là giả định lý thuyết, không phải tính chất quan sát được:**
   Ta không bao giờ đo được đồng thời `a_Z` và `a_X` tại cùng một thời điểm trên cùng một vệt dữ liệu. Mô hình phải ước lượng `a_Z` mà không có kênh ERS. Đáng ngại hơn, chiến lược xả/cắt ERS thường thay đổi **đồng biến (confounder)** ngay trên đoạn thẳng mở X-mode — nên sai số mô hình công suất có thể chi phối phần dư `r(t)`. Phần ramp-down theo tốc độ (mục 3.1) là hàm tất định của `v` nên mô hình hóa được; phần khó là cắt/thu hồi theo chiến lược và Overtake Mode.
2. **X-mode là một sườn dốc chuyển tiếp (*ramp*), không phải bước nhảy vuông góc (*step*):**
   Cơ cấu đóng mở cánh có độ trễ cơ học và độ trễ ổn định luồng khí (Technical Regulations quy định thời gian chuyển giữa hai vị trí **không quá 400 ms**, tính từ lúc ECU chuẩn của FIA phát lệnh đến lúc cảm biến vị trí xác nhận — *theo bản tóm tắt thứ cấp trích fia.com, cần đọc điều khoản gốc*; thời gian thực có thể ngắn hơn, ước lượng 0.2–0.4 s; cộng thêm thời gian ổn định luồng khí chưa có nguồn), nên `Δa_X(t)` tăng dần theo sườn dốc rồi mới bão hòa. Điều này ảnh hưởng trực tiếp tới thiết kế bộ phát hiện ở Giai đoạn 4–5.
3. **Vấn đề khả nhận dạng (Identifiability):**
   Từ telemetry, ta **chỉ ước lượng được hệ số gộp `k_Z` và `Δk`**, không thể tách riêng từng biến `Cd`, `A`, `m_eff`. Các giá trị `Cd`, `A`, `m_eff` ở mục 5 dưới đây chỉ dùng để kiểm tra độ hợp lý vật lý (sanity check), không phải các bậc tự do độc lập để fit mô hình.

---

## 5. Bộ tham số tham chiếu thận trọng (sát Silverstone 2026)

Để tránh đánh giá quá lạc quan khả năng phát hiện, ta chọn bộ tham số **thận trọng** (xe 2026 hẹp hơn, lực cản nền thấp hơn, tính cả nhiên liệu giữa chặng + quán tính quay và không khí mùa hè Silverstone):

| Tham số | Giá trị tham chiếu (Baseline) | Khoảng hợp lý | Ghi chú |
| --- | --- | --- | --- |
| `m` / `m_eff` | 805 / 840 kg | 790 – 900 kg (`m_eff`) | Khối lượng tối thiểu 2026 là 768 kg (gồm tay đua và lốp khô, **không gồm nhiên liệu**) + khoảng nửa bình nhiên liệu (~35 kg nếu xuất phát ~70 kg) ≈ 803 kg; cộng quán tính quay (~4%) |
| `ρ` | 1.18 kg/m³ | 1.10 – 1.23 kg/m³ | Mùa hè ~20–25°C tại Silverstone |
| `A` | 1.32 m² | 1.25 – 1.38 m² | Xe F1 2026 hẹp hơn (1900 mm), lốp trước 275 mm (−25 mm) và lốp sau 375 mm (−30 mm) theo Pirelli. Giá trị `A` vẫn là giả định |
| `Cd_eff_Z` | 0.78 | 0.70 – 0.90 | Lực cản nền thấp hơn xe đời 2022–2025 |
| `Cd_eff_X` | 0.63 | 0.55 – 0.72 | Cả cánh trước và cánh sau cùng mở ở F1 2026 |
| `ΔCd_eff` | 0.15 | 0.10 – 0.22 | Tương ứng giảm **~11% – 31%** trên toàn khoảng `Cd_eff_Z` (hoặc ~13% – 28% quanh baseline 0.78) |
| **`k_Z`** *(tham số nhận dạng)* | **0.000723 m⁻¹** | 0.00060 – 0.00085 m⁻¹ | Hệ số gộp thực sự ước lượng được từ dữ liệu. Khoảng này là chủ quan; tổ hợp cực trị của các khoảng tham số trên cho ~0.00053 – 0.00097 |
| **`Δk`** *(tham số nhận dạng)* | **0.000139 m⁻¹** | 0.00009 – 0.00020 m⁻¹ | Độ giảm `k` khi mở X-mode |

Hệ số quy đổi từ `ΔCd_eff` sang `Δk` ở baseline:

```text
(ρ × A) / (2 × m_eff) = (1.18 × 1.32) / (2 × 840) = 0.000927 m⁻¹
```

### Kiểm tra nhanh cân bằng công suất tại `V_max` (Sanity Check)

Tại `V_max` gia tốc bằng 0, nên:

```text
η × (P_ICE + P_ERS(V_max)) = m_eff × (k × V_max² + a_roll) × V_max
```

Với bộ baseline (`k_Z = 0.000723`, `k_X = 0.000584 m⁻¹`, `m_eff = 840 kg`, `a_roll ≈ 0.14 m/s²`, `η = 0.95`, `P_ICE = 400 kW`), giải phương trình cho hai kịch bản chặn:

| Kịch bản công suất | `V_max` X-mode | `V_max` Z-mode |
| --- | --- | --- |
| Chỉ ICE (ERS bị cắt/thu hồi hoàn toàn) | ≈ 327 km/h | ≈ 305 km/h |
| ICE + ERS theo trần ramp-down tiêu chuẩn (mục 3.1) | ≈ 342 km/h | ≈ 335 km/h |

Ví dụ minh họa tại `330 km/h` (`91.67 m/s`), X-mode:

```text
a_resist = 0.000584 × 91.67² + 0.14 ≈ 5.05 m/s²
P_wheel  = 840 × 5.05 × 91.67 ≈ 389 kW      →   P_engine = P_wheel / η ≈ 409 kW
```

`409 kW` chỉ khớp kịch bản **ICE-only**. Theo trần ramp-down tiêu chuẩn, ERS tại 330 km/h vẫn còn `350 − 5×40 = 150 kW`, nên công suất khả dụng thực ra là `0.95 × 550 ≈ 522 kW`.

**Nhận xét:**
- Khoảng `V_max` X-mode ≈ 327 – 342 km/h không mâu thuẫn với tốc độ speed trap công khai đã thấy ở các chặng 2026 (khoảng 324 – 341 km/h tại Trung Quốc, khác chặng và chưa tách X-mode/Overtake). Bộ tham số **không vô lý**, nhưng phép kiểm tra này **chưa xác nhận** từng tham số.
- Độ nhạy: sai số `±5%` ở `k_X` làm công suất cần thiết tại 330 km/h đổi ~`±20 kW`, tương đương `V_max` lệch ~`±5 km/h`.
- Chênh lệch `V_max` giữa Z và X là ~22 km/h nếu chỉ có ICE nhưng chỉ ~7 km/h nếu có đủ ERS. Cùng một `Δk`, hiệu ứng quan sát được phụ thuộc mạnh vào trạng thái ERS, nên cảnh báo confounder ở mục 4 là thực chất.

---

## 6. Ước lượng `Δa_X` theo dải tốc độ, Độ nhạy & Ngân sách nhiễu

Sử dụng công thức theo tham số nhận dạng `Δk` (kèm quy đổi tương đương `ΔCd_eff` ở baseline):

```text
Δa_X(v) = Δk × v² = 0.000927 × ΔCd_eff × v²
```

| Tốc độ `v` (km/h) | `v` (m/s) | `Δk = 0.000093` (`ΔCd_eff = 0.10`) | `Δk = 0.000139` (`ΔCd_eff = 0.15`) | `Δk = 0.000204` (`ΔCd_eff = 0.22`) | Quy đổi ra `g` (baseline) | Ghi chú vùng tốc độ |
| --- | --- | --- | --- | --- | --- | --- |
| 150 | 41.67 | 0.16 m/s² | 0.24 m/s² | 0.35 m/s² | 0.025 g | Tham chiếu (có thể traction-limited / chuyển số) |
| 200 | 55.56 | 0.29 m/s² | 0.43 m/s² | 0.63 m/s² | 0.044 g | Tham chiếu (vùng chuyển tiếp) |
| 250 | 69.44 | 0.45 m/s² | 0.67 m/s² | 0.98 m/s² | 0.068 g | Vùng hoạt động X-mode |
| 280 | 77.78 | 0.56 m/s² | 0.84 m/s² | 1.23 m/s² | 0.086 g | Vùng hoạt động X-mode |
| 300 | 83.33 | 0.64 m/s² | 0.97 m/s² | 1.42 m/s² | 0.098 g | Vùng hoạt động X-mode |
| 320 | 88.89 | 0.73 m/s² | 1.10 m/s² | 1.61 m/s² | 0.112 g | Vùng hoạt động X-mode (dễ bị ERS ramp-down) |

### 6.1. Độ nhạy của tín hiệu

```text
∂(Δa_X) / ∂(Δk)     = v²
∂(Δa_X) / ∂(ΔCd_eff) = (ρ × A) / (2 × m_eff) × v²
```

Tại 300 km/h, cứ mỗi `0.05` thay đổi trong `ΔCd_eff` (tương ứng `Δk` đổi `4.6 × 10⁻⁵ m⁻¹`) sẽ làm `Δa_X` thay đổi `≈ 0.32 m/s²`.

### 6.2. Ngân sách nhiễu (Vật lý & Lượng tử hóa dữ liệu)

Để đánh giá khả năng tách tín hiệu **0.5 – 1.0 m/s²** ở dải 250–300 km/h, cần đặt cạnh cả **nhiễu vật lý** lẫn **nhiễu đo của OpenF1**:

1. **Nhiễu lượng tử hóa từ telemetry OpenF1 (`car_data`):**
   - Tần số lấy mẫu thực tế khoảng **3–4 Hz** (`Δt ≈ 0.27 s`) và tốc độ được lưu dạng **số nguyên km/h** (`q = 1 km/h = 0.278 m/s`).
   - Một bậc lượng tử trong sai phân thô tạo ra `Δa ≈ 0.278 / 0.27 ≈ 1.03 m/s²`. Đây là **giá trị đỉnh** của một bước, cùng bậc với toàn bộ tín hiệu X-mode. Nhiễu RMS của sai phân (giả sử sai số lượng tử đều trong ±0.5 km/h và độc lập giữa các mẫu) là:
     ```text
     σ_diff ≈ √2 × (q / √12) / Δt ≈ 0.42 m/s²
     ```
   - Ước lượng độ dốc bằng hồi quy tuyến tính trên `N` mẫu liên tiếp giảm nhiễu mạnh:
     ```text
     σ_a ≈ (q / √12) × √( 12 / (N × (N² − 1)) ) / Δt
     ```

     | `N` | Cửa sổ | `σ_a` |
     | --- | --- | --- |
     | 4 | ~1.1 s | 0.13 m/s² |
     | 5 | ~1.35 s | 0.09 m/s² |
     | 8 | ~2.2 s | 0.05 m/s² |
     | 10 | ~2.7 s | 0.03 m/s² |

   - Kết luận: nhận xét *"càng nhanh càng dễ tách khỏi nhiễu"* chỉ đúng với nhiễu vật lý nền. Với nhiễu lượng tử, cửa sổ làm mượt ~1.3–2 s đưa nhiễu xuống 0.05–0.09 m/s² (<10% tín hiệu), nhưng cửa sổ đó đã gần bằng mục tiêu độ trễ ≤ 2 giây và thời gian chuyển tiếp của cánh. Các con số trên dựa trên giả định nhiễu độc lập; nên dùng timestamp thực của từng mẫu thay vì `Δt` cố định, và dùng Savitzky–Golay / Kalman ở Giai đoạn 4.

2. **Núp gió (`slipstream / tow`):**
   ```text
   Δa_tow(v) = s_tow(gap) × k_Z × v²
   ```
   Có **đúng dạng `v²`** và cùng bậc độ lớn (10–30% của `k_Z × v²`) như X-mode.

3. **Thay đổi công suất `ΔP`** (bật/tắt ERS, clipping hoặc ramp-down):
   ```text
   Δa_P = η × ΔP / (m_eff × v)
   ```
   Ngược chiều quy luật tốc độ với X-mode (`1/v` thay vì `v²`), nhưng biên độ rất lớn: tại 300 km/h với `η = 0.95`, thay đổi `100 kW` tạo ra `Δa_P ≈ 1.36 m/s²` — lớn hơn cả tín hiệu X-mode baseline!
   - Thu hồi điện kiểu *superclip* có đỉnh `350 kW` (theo điều chỉnh quy định 2026): nếu quy đổi toàn bộ về bánh xe thì `Δa_P ≈ 4.7 m/s²` ở 300 km/h (thực tế nhỏ hơn), gấp ~5 lần tín hiệu X-mode.
   - Ramp-down tiêu chuẩn đổi công suất `5 kW` mỗi km/h (≈ 18 kW/s khi `a ≈ 1 m/s²`). Đây là hàm tất định của `v` nên khử được bằng mô hình, khác với cắt/thu hồi theo chiến lược.

4. **Gió dọc `v_w`** (xấp xỉ bậc nhất khi `|v_w| << v`, quy ước `v_w > 0` là gió ngược, `v_w < 0` là gió xuôi):
   ```text
   Δa_wind ≈ -2 × k_Z × v × v_w
   ```
   Ví dụ: gió xuôi `v_w = -5 m/s` ở 300 km/h với `k_Z = 0.000723 m⁻¹` tạo ra `≈ +0.60 m/s²`.

5. **Sai số ước lượng hệ số cơ sở `δk_Z = k_Z_ước_lượng - k_Z_thật`:**
   ```text
   Δa_bias(v) = δk_Z × v²
   ```
   Có đúng dạng `v²` như tín hiệu X-mode.

6. **Tương quan giữa các nguồn nhiễu:** Overtake Mode (giữ `350 kW` tới ~337 km/h) và núp gió `s_tow` cùng xuất hiện khi xe cách xe trước ≤ 1 giây. Hai nguồn này có dấu cùng chiều (đều làm tăng gia tốc) và cùng phụ thuộc `gap`, nên không thể coi là nhiễu độc lập khi Monte Carlo ở Giai đoạn 6; cần lấy mẫu chung theo `gap`.

---

## 7. Tích hợp dữ liệu thời tiết & khoảng cách từ OpenF1

> **Ghi chú dữ liệu (TODO — ETL):** Hiện tại pipeline/schema trong [schema.md](schema.md) mới thu thập `car_data`, `location`, `laps`, `sessions` và **chưa kéo `/v1/weather`, `/v1/race_control`, `/v1/intervals`, `/v1/stints`** của OpenF1. Danh sách đầy đủ và thứ tự ưu tiên nằm ở mục 10.

### 7.1. Tính mật độ không khí `ρ(t)` từ `/v1/weather`

- **Công thức không khí khô** (từ `air_temperature` °C và `pressure` mbar/hPa, chính xác ~99%):

```text
p   = pressure × 100                  (Pa)
T_K = air_temperature + 273.15        (K)
ρ   = p / (287.05 × T_K)              (kg/m³)
```

- **Công thức không khí ẩm** (bổ sung `humidity` %):

```text
p_sat = 610.78 × exp(17.27 × T_C / (T_C + 237.3))   (Pa)
p_v   = (humidity / 100) × p_sat                     (Pa)
p_d   = p - p_v                                      (Pa)
ρ     = p_d / (287.05 × T_K) + p_v / (461.495 × T_K)
```

*Lưu ý:*
- Cứ tăng **+10°C** thì `ρ` (và kéo theo `k_Z`, `k_X`, `Δa_X`) giảm **~3.4%**.
- Cần kiểm tra xem `pressure` từ OpenF1 là áp suất tại trạm (station pressure) hay đã quy về mực nước biển (sea-level pressure); nếu quy về mực nước biển thì `ρ` tại Silverstone (~150 m) sai ~1–2% và tại các chặng cao (như Mexico City) sẽ sai rất lớn. Cách kiểm tra: so với METAR (QNH) của sân bay gần nhất (mục 10).
- **Số liệu thực (phiên đua chính Silverstone 2026, `session_key = 11326`, đầu phiên):** `pressure ≈ 1007 hPa`, `air_temperature ≈ 22.8°C`, `humidity ≈ 56%` → `ρ ≈ 1.185 kg/m³` (không khí khô) hoặc `≈ 1.179 kg/m³` (không khí ẩm), khớp giá trị baseline `1.18` ở mục 5. Dữ liệu cập nhật khoảng 1 phút một mẫu.

### 7.2. Gió dọc, mưa và khoảng cách xe trước

- **Gió dọc từ `wind_speed` (m/s) và `wind_direction` (độ 0–359° theo la bàn):**

```text
v_w   = wind_speed × cos(wind_direction - ψ_compass)
v_air = v + v_w
```

  *Giới hạn cần lưu ý:*
  - Công thức trên giả định `wind_direction` theo quy ước khí tượng, tức là hướng gió thổi **từ** đâu tới (gió thổi từ phía xe đang hướng tới là gió ngược, `cos = 1`). Cần xác nhận quy ước này trong tài liệu OpenF1; nếu ngược lại thì đổi dấu `v_w`.
  - `ψ_compass` phải là góc hướng chạy đã quy về **hệ la bàn** (0° = Bắc, tăng theo chiều kim đồng hồ). Hướng tính từ `location (x, y)` của OpenF1 nằm trong hệ tọa độ riêng của từng đường đua nên **cần hiệu chỉnh góc xoay `ψ_offset`** trước khi dùng.
  - Trạm thời tiết chỉ đo tại 1 điểm trên sân với tần suất ~1 phút/lần nên không phản ánh chính xác gió cục bộ dọc từng đoạn thẳng; công thức trên cũng bỏ qua hiệu ứng gió ngang gây góc *yaw* làm đổi `Cd`.
  - Gió đầu phiên đua chính Silverstone 2026 chỉ khoảng `0.5 – 1.4 m/s`, tức `|Δa_wind| ≤ ~0.17 m/s²` ở 300 km/h ngay cả khi gió thổi thẳng dọc đoạn thẳng. Với phiên này có thể tạm bỏ qua việc tính `ψ_offset`; các phiên/chặng gió mạnh hơn thì cần.
- **`rainfall` (0 hoặc 1):** dùng để gắn cờ điều kiện ướt ở Giai đoạn 4–5. Theo nguồn thứ cấp, Race Director có quyền tắt kích hoạt đầy đủ active aero khi đường ướt, và có chế độ **mở một phần** (chỉ cánh trước hoặc chỉ cánh sau ở X-mode). Nếu đúng, phiên ướt không chắc là đối chứng âm sạch mà có thể có `Δk` nhỏ hơn. *Cần đối chiếu Sporting Regulations.*
- **`/v1/race_control`:** Silverstone 2026 **không có thông báo nào về X-mode / active aero**, nhưng có thông báo `OVERTAKE ENABLED` / `OVERTAKE DISABLED`. Dùng được để đánh dấu các khoảng Overtake Mode bị tắt, tức loại bỏ được một nguồn nhiễu đồng biến theo `gap` (mục 6.2, ý 6).
- **`track_temperature` (°C):** ảnh hưởng gián tiếp đến `C_rr` và độ bám lốp.
- **`gap` từ `/v1/intervals`:** dùng để gắn cờ hoặc mô hình hóa hệ số núp gió `s_tow(gap)`.

---

## 8. Liên kết sang Giai đoạn 3 & Hướng hiệu chuẩn thực nghiệm

Từ mô hình Z-mode `a_Z_dự_đoán(v)`, phần dư gia tốc (*residual*) là:

```text
r(t) = a_obs(t) - a_Z_dự_đoán(v(t))
```

Do các giới hạn đã phân tích ở trên (thiếu kênh ERS, sai số `δk_Z` có dạng `v²`, nhiễu tow và lượng tử hóa), khi bước sang Giai đoạn 3–6 cần ưu tiên các chiến lược sau:

1. **Hiệu chuẩn `k_Z` trực tiếp từ dữ liệu thực (lift-off / coasting):** tận dụng các đoạn tay đua nhả ga mà chưa phanh (`F_drive ≈ 0`, `a ≈ -k_Z × v² - (m / m_eff) × C_rr × g`) để ước lượng `k_Z` thực nghiệm thay vì phụ thuộc bảng giả định. *Cảnh báo:* trên xe 2026 `F_drive ≈ 0` chưa chắc đúng vì MGU-K có thể thu hồi ngay khi nhả ga, cộng với phanh động cơ; ngoài ra đoạn nhả ga thường ở tốc độ thấp hơn vùng 250–300 km/h nên `k_Z` phải ngoại suy theo `v²`. Dùng kênh `throttle` / `brake` của `car_data` để chọn đoạn, và coi `k_Z` hiệu chuẩn được là ước lượng có thể lệch.
2. **Ưu tiên phát hiện điểm chuyển (*change-point detection*) trên `a(t)` / `r(t)`** hơn là chỉ dùng ngưỡng tuyệt đối trên `r(t)`, nhằm kháng sai số lệch nền `δk_Z × v²` và sai số công suất chậm.
3. **Dùng tập đối chứng âm thực tế:** so sánh cùng đoạn thẳng, cùng tốc độ trong điều kiện không mở X-mode (ví dụ phiên ướt hoặc xe không kích hoạt) để kiểm chứng mô hình `a_Z`.
4. **Mô phỏng Monte Carlo ở Giai đoạn 6:** lấy mẫu đồng thời trên toàn bộ không gian tham số (`k_Z`, `Δk`, gió, `s_tow`, `ΔP`, độ trễ cơ cấu, nhiễu lượng tử hóa) thay vì chỉ quét đơn biến `ΔCd`.

---

## 9. Tài liệu tham khảo

- **Joseph Katz** — *Race Car Aerodynamics: Designing for Speed* (nền tảng công thức `Cd`, `CL`, `CdA`, động lực học dọc).
- **Simon McBeath** — *Competition Car Aerodynamics* (số liệu thực nghiệm và đánh đổi drag vs downforce).
- **Adrian Newey** — *How to Build a Car* (trực giác thiết kế khí động học F1).
- **Willem Toet** — chuỗi bài viết kỹ thuật trên LinkedIn / *Racecar Engineering* (slipstream/tow, dirty air, ảnh hưởng của gió).
- **FIA 2026 Formula 1 Technical Regulations** (`fia.com`) — nguồn đối chiếu chính thức cho quy định Active Aero (Z-mode / X-mode), điều kiện ướt và Power Unit (ERS ramp-down / Override).
- **Nguồn thứ cấp cho đường cong ERS 2026 và superclip** (chưa thay thế được văn bản FIA): [formulakite.org — MGU-K harvesting](https://formulakite.org/tech/how-red-bulls-2026-ford-power-unit-mgu-k-harvesting-works/), [FIA — Refinements to the 2026 regulations](https://fia.com/news/refinements-2026-fia-formula-1-regulations-agreed-all-stakeholders).
- **KYLE.ENGINEERS**, **Chain Bear**, **Driver61** (YouTube) — trực quan hóa dòng khí, drag, slipstream và active aero.

---

## 10. Nguồn dữ liệu & tài liệu cần bổ sung

### 10.1. Data đã có trong DB, chỉ cần khai thác

| Data | Dùng cho | Ghi chú |
| --- | --- | --- |
| `location.z` + chiều dài cung theo `x, y` | Độ dốc `θ` từng đoạn thẳng | Cần xác nhận đơn vị của `z` |
| `location` của tất cả xe cùng lúc | `gap` tới xe trước cho `s_tow(gap)` | Chi tiết hơn `/v1/intervals` |
| `laps.i1_speed`, `i2_speed`, `st_speed` | Đối chiếu kiểm tra `V_max` (mục 5) | |
| `car_data.throttle`, `brake` | Chọn đoạn nhả ga để hiệu chuẩn `k_Z` (mục 8) | |
| `car_data.drs` | — | **Không có giá trị trong năm 2026**, không dùng được |

### 10.2. Cần kéo thêm từ OpenF1 (TODO — ETL)

| Ưu tiên | Endpoint | Dùng cho | Giới hạn đã biết |
| --- | --- | --- | --- |
| 1 | `/v1/race_control` | Khoảng `OVERTAKE ENABLED/DISABLED`, cờ, thông báo đường trơn/mưa | Silverstone 2026 không có thông báo về X-mode |
| 1 | `/v1/weather` | `ρ(t)`, gió, `rainfall` (mục 7) | ~1 phút/mẫu, đo tại 1 điểm |
| 2 | `/v1/intervals` | Kiểm tra chéo `gap` tính từ `location` | Chỉ có ở phiên đua chính, ~4 s/mẫu |
| 3 | `/v1/stints` | Loại lốp, tuổi lốp (ảnh hưởng `C_rr`) | Ảnh hưởng nhỏ |

### 10.3. Data bên ngoài (chỉ để xác nhận OpenF1)

- **METAR sân bay gần Silverstone** (lưu trữ miễn phí: Iowa State IEM ASOS): so `pressure` của OpenF1 với QNH để biết là áp suất trạm hay áp suất quy về mực nước biển.
- **Open-Meteo Historical API / ERA5**: đối chiếu thô nhiệt độ, áp suất, gió theo giờ.

### 10.4. Văn bản FIA cần đọc trực tiếp

Tải tại fia.com → Regulations → FIA Formula One World Championship → 2026 (luôn lấy bản *issue* mới nhất vì luật đã sửa giữa mùa).

| Văn bản | Thay cho giả định nào trong file | Trạng thái hiện tại |
| --- | --- | --- |
| **Section C — Technical Regulations**, phần Power Unit (điều khoản MGU-K, được trích là Art. 5.4.7) | Đường cong ramp-down ERS, Overtake Mode (mục 3.1) | Nguồn thứ cấp mâu thuẫn: `1800 − 5v` hay `1850 − 5v`, về 0 ở 345 hay 355 km/h. Đã đọc Art. 5.19–5.21 của *PU Technical Regulations Issue 1 (16/8/2022)*: không có đường cong này (chỉ có an toàn, khối lượng, cơ khí). Issue 1 cũng quá cũ, cần bản mới nhất |
| **Section C — Technical Regulations**, phần Aero (Art. C3) | Thời gian chuyển trạng thái cánh (mục 4) | Nguồn thứ cấp: ≤ 400 ms từ lệnh ECU đến cảm biến vị trí |
| **Section C — Technical Regulations**, khối lượng | `m` (mục 5) | Nguồn thứ cấp: 768 kg (724 kg + lốp khô), không gồm nhiên liệu |
| **Section C — Power Unit**, giới hạn năng lượng nhiên liệu | Mức hao nhiên liệu kg/vòng (mục 2) | Nguồn thứ cấp: tối đa 3000 MJ/h, không giới hạn khối lượng nhiên liệu mỗi chặng, mục tiêu ~70 kg |
| **Section B — Sporting Regulations** | Khi nào được bật X-mode, quy định đường ướt, chế độ mở một phần (mục 7.2) | Nguồn thứ cấp: Race Director được tắt kích hoạt đầy đủ |
| **Thông cáo FIA về điều chỉnh luật 2026** (áp dụng từ Miami) | Superclip, 350/250 kW theo vùng (mục 3.1, 6.2) | Đã có link ở mục 9. Thông cáo nêu: superclip tăng từ 250 lên 350 kW, năng lượng thu hồi tối đa mỗi vòng giảm từ 8 xuống 7 MJ, Boost trong đua giới hạn +150 kW |
| **Event Notes / quyết định Race Director** (trang Documents của fia.com) | Vùng active aero từng chặng, bản đồ riêng (Monaco), các chặng áp giới hạn năng lượng thấp hơn (tăng từ 8 lên 12 chặng) | Chưa đọc |

> **Lưu ý về con số "giảm 55% lực cản, 30% downforce"** trong thông cáo FIA công bố luật 2026 (6/2024): đây là so sánh **xe 2026 với xe thế hệ trước**, không phải chênh lệch giữa Z-mode và X-mode. Không dùng trực tiếp để suy ra `ΔCd`.

### 10.5. Tài liệu kỹ thuật cho `Cd`, `CL`, `C_rr`

- Luận văn / bài báo CFD về xe F1 thế hệ 2022+ (ví dụ các nhóm ở Politecnico di Milano, UPC, University of Dayton): cho bậc độ lớn của lực cản và downforce từng bộ phận. Lưu ý đây là mô hình CAD đơn giản hóa của luật 2022, không phải xe 2026.
- Pirelli (thông cáo kỹ thuật lốp 2026): kích thước lốp 275 / 375 mm, đường kính giảm 15 / 10 mm, vẫn vành 18 inch. Chưa có số liệu `C_rr` công khai.

### 10.6. Kiểm chứng bằng video (Giai đoạn 8)

Chưa có nguồn: tài khoản F1 TV Pro đã hết hạn. Lựa chọn khi tới Giai đoạn 8:
- Gia hạn F1 TV Pro theo tháng chỉ trong thời gian gắn nhãn.
- Dùng clip onboard miễn phí trên kênh YouTube chính thức của F1: ngắn, không có mốc thời gian để đồng bộ với telemetry, chỉ đủ để đo độ trễ chuyển cánh từng khung hình.
- Giai đoạn 7 (đối chiếu vùng FIA) không cần video, nên có thể làm trước.
