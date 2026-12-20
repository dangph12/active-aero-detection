# Giai đoạn 2 — Công thức Động lực học & Mô hình Khí động học (X-mode)

Tài liệu này tổng hợp các công thức vật lý cốt lõi của **Giai đoạn 2** trong [roadmap.md](roadmap.md), nhằm mô hình hóa gia tốc dọc của xe F1 2026, định lượng dấu hiệu đặc trưng khi cánh gió chủ động chuyển từ **Z-mode** (cánh đóng, lực ép cao — tên chính thức trong luật `Art. C3.11.6` là **Corner Mode**) sang **X-mode** (cánh mở, lực cản thấp — tên chính thức trong luật là **Straight Mode**), đồng thời ghi nhận rõ các giới hạn nhận dạng và nguồn nhiễu thực tế. *(Tài liệu giữ ký hiệu `Z-mode` / `X-mode` để đồng bộ với [roadmap.md](roadmap.md)).*

---

## Tóm tắt nhanh (dành cho người không theo dõi F1)

Hãy hình dung bạn đưa bàn tay ra ngoài cửa sổ khi xe đang chạy nhanh: nếu dựng nghiêng bàn tay chắn gió, luồng gió sẽ ấn mạnh tay xuống nhưng đồng thời cản tay lại; nếu xoay ngang bàn tay song song với mặt đất, tay sẽ lướt đi nhẹ nhàng hơn hẳn.

Trên xe đua F1 thế hệ 2026, hệ thống **cánh gió chủ động (active aero)** ở đầu và đuôi xe hoạt động đúng theo nguyên lý đó:
- **Khi vào cua (Z-mode / Corner Mode):** cánh gió dựng nghiêng để gió ép chặt xe xuống mặt đường, giúp lốp bám đường không bị trượt văng ra ngoài. Đổi lại, xe bị cản gió rất nặng.
- **Khi ra đoạn thẳng (X-mode / Straight Mode):** tay đua bấm nút xoay phẳng cả cánh trước lẫn cánh sau (chỉ mất chưa tới 0.4 giây) để giảm lực cản không khí khoảng **15% – 25%**, giúp xe vọt đi nhanh hơn.

**Bài toán của dự án:** Nguồn dữ liệu công khai trên mạng chỉ ghi lại tốc độ xe (km/h) vài lần mỗi giây chứ **không hề có dòng nào báo lúc nào cánh đang đóng hay mở**. Tài liệu này dùng vật lý cơ bản (`Lực = Khối lượng × Gia tốc`) để tính xem khi cánh mở ra, chuyển động của chiếc xe để lại "dấu vân tay" như thế nào trên dữ liệu tốc độ.

**Ba kết luận quan trọng nhất của Giai đoạn 2:**
1. **Tín hiệu cần tìm lớn cỡ nào?**
   Lực cản không khí tăng theo **bình phương tốc độ** (xe chạy nhanh gấp đôi thì sức cản gió mạnh gấp bốn). Vì vậy ở tốc độ chậm, việc mở cánh hầu như không tạo khác biệt rõ rệt; nhưng ở tốc độ **250 – 300 km/h**, mở cánh giúp xe **tăng tốc nhanh hơn thêm khoảng `0.5 – 1.0 m/s²`** (cỡ độ vọt của một đoàn tàu điện rời ga, cộng thêm vào đà tăng tốc sẵn có của xe).
2. **Vì sao không dễ nhận ra ngay?**
   Tín hiệu `0.5 – 1.0 m/s²` đó rất dễ bị lẫn hoặc bị lấn át bởi **4 yếu tố gây nhiễu** ngoài đời thực:
   - *Động cơ điện tăng/giảm bất ngờ:* xe F1 2026 là xe lai (nửa động cơ xăng, nửa mô-tơ điện cực mạnh). Mô-tơ điện có thể tự giảm lực kéo hoặc chuyển sang chế độ sạc pin ngay giữa đoạn thẳng mà dữ liệu công khai không hiển thị — tạo ra độ hụt gia tốc lớn gấp vài lần hiệu ứng mở cánh.
   - *Núp gió xe trước:* giống người đi xe đạp núp sát sau lưng người đi trước cho đỡ cản gió; hiệu ứng này làm xe vọt lên theo quy luật y hệt như khi mở cánh.
   - *Gió trời và độ dốc:* chạy xuôi gió nhẹ hoặc xuống dốc thoai thoải cũng làm xe tăng tốc nhanh hơn.
   - *Dữ liệu bị làm tròn thô:* tốc độ công khai chỉ báo số nguyên (ví dụ `280`, `281` km/h) khoảng 3–4 lần/giây; nếu chỉ lấy hai con số liên tiếp trừ cho nhau thì sai số làm tròn đã nhảy tới `~1 m/s²`, ngang ngửa cả tín hiệu thật.
3. **Hướng giải quyết cho các giai đoạn sau:**
   Thay vì chỉ nhìn một ngưỡng cố định dễ đoán nhầm, thuật toán sẽ phải **làm mượt dữ liệu trong khoảng 1 – 1.5 giây** để triệt nhiễu làm tròn (vẫn kịp mục tiêu phát hiện dưới 2 giây), kết hợp với vị trí các xe khác (để biết có đang núp gió không) và tìm **điểm chuyển nhịp gia tốc** ở vùng tốc độ cao trên `250 km/h`.

*(Từ Mục 1 trở xuống là hệ thống ký hiệu, phương trình chi tiết và trích dẫn điều khoản luật kỹ thuật dùng để lập trình mô hình).*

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
> - Khối lượng `m` giảm dần theo nhiên liệu tiêu thụ trong cuộc đua. Luật 2026 (**Section C, Issue 19, Art. C5.2.3–C5.2.4**) không giới hạn tổng khối lượng nhiên liệu mỗi chặng mà giới hạn lưu lượng năng lượng tối đa `3000 MJ/h` (và `0.27 × N_rpm + 165 MJ/h` khi dưới `10,500 rpm`). Nếu xuất phát với ~70 kg nhiên liệu (*mục tiêu thiết kế theo nguồn thứ cấp*) cho ~52 vòng Silverstone thì mức hao khoảng `~1.3–1.4 kg/vòng`, làm hệ số `k` trôi tăng nhẹ vài % từ đầu đến cuối chặng.

---

## 3. Phân tích từng thành phần lực

### 3.1. Lực kéo từ bộ động lực (`F_drive` — ICE + ERS 2026)

Công suất truyền tới bánh sau bằng tổng công suất động cơ đốt trong và mô-tơ điện nhân với hiệu suất truyền động:

```text
P_wheel(v, t) = η × (P_ICE(t) + P_ERS(v, t))
```

Theo Art. 5.20.2 (PU Technical Regulations) và cấu trúc năng lượng tại **Art. C5.2 (Section C Technical Regulations, Issue 19 — 25/06/2026)**, MGU-K nối cơ khí cố định với trục khuỷu nên đi qua cùng hộp số (hiệu suất `η`) như ICE. Ngoài ra:
- Các giới hạn công suất ERS-K trong `Art. C5.2.7–C5.2.8` được quy định theo **công suất điện DC** (`P_ERS_DC`) đo tại bus DC cao áp của CU-K (`Art. C5.2.14`).
- Theo **`Art. C5.2.21`**, phần mềm SECU áp hệ số hiệu suất cố định **`0.97`** (hoặc nghịch đảo `1 / 0.97`) khi quy đổi giữa đại lượng điện và cơ:
  ```text
  P_ERS(v, t) = 0.97 × P_ERS_DC(v, t)       khi xả điện đẩy xe (P_ERS_DC ≥ 0, tối đa 339.5 kW cơ)
  P_ERS(v, t) = P_ERS_DC(v, t) / 0.97       khi thu hồi / superclip (P_ERS_DC < 0, rút tối đa ~360.8 kW cơ)
  ```

Ở vùng tốc độ trung bình–cao nơi xe bị giới hạn bởi công suất (*power-limited*, không còn trượt bánh hay chuyển số dày):

```text
F_drive(v, t) = P_wheel(v, t) / v

a_drive(v, t) = η × (P_ICE(t) + P_ERS(v, t)) / (m_eff × v)
```

> **Lưu ý quan trọng về thực tế F1 2026 (đã đối chiếu Section C, Issue 19 — 25/06/2026):**
> - `P_ICE(t)` **không hằng số** ở 400 kW: phụ thuộc giới hạn lưu lượng năng lượng nhiên liệu (`≤ 3000 MJ/h`, dưới `10,500 rpm` là `0.27 × N_rpm + 165 MJ/h` theo `Art. C5.2.3–C5.2.4`; tải một phần theo `Art. C5.2.5`).
> - `P_ERS_DC(v, t)` **không hằng số** và **không có kênh telemetry công khai**: bị chặn bởi trị tuyệt đối `|P_ERS_DC| ≤ 350 kW` cho cả xả lẫn nạp (`Art. C5.2.7`), các đường cong trần theo tốc độ (`Art. C5.2.8`), cửa sổ pin `ΔSoC ≤ 4 MJ` (`Art. C5.2.9`), giới hạn nạp `≤ 8.5 MJ/vòng` (có thể hạ xuống `7 MJ` hoặc `≥ 5 MJ` ở phân hạng, cộng tối đa `+0.5 MJ` theo `Art. B7.2` → tối đa `9 MJ/vòng`, `Art. C5.2.10`), và giới hạn mô-men xoắn `|T_MGUK| ≤ 500 Nm` quy về trục khuỷu (`Art. C5.2.11`).
> - Ở tốc độ thấp (`~150–200 km/h`), xe có thể còn bị giới hạn độ bám (*traction-limited*) hoặc đang chuyển số, nên công thức `P / v` không còn hợp lệ. (Khi xuất phát đứng, MGU-K chỉ được phép đẩy từ `50 km/h` trừ trường hợp cứu hộ gia tốc tối thiểu của SECU — `Art. C5.2.12`).

**Trần công suất điện DC của ERS-K dùng để đẩy xe (`Art. C5.2.7` & `Art. C5.2.8`, `v` tính bằng km/h):**

1. **Khi Overtake KHÔNG bật (`C5.2.7` + `C5.2.8.i`):**
```text
P_ERS_DC_max(v) = 350 kW                   nếu v < 290
                = 1800 − 5 × v   (kW)      nếu 290 ≤ v < 340   (250 kW tại 310; 100 kW tại 340)
                = 6900 − 20 × v  (kW)      nếu 340 ≤ v < 345
                = 0                        nếu v ≥ 345
```

2. **Khi Overtake BẬT (`C5.2.7` + `C5.2.8.ii`, điều kiện kích hoạt quy định tại `Art. B7.2`):**
```text
P_ERS_DC_max(v) = 350 kW                   nếu v ≤ 337.5
                = 7100 − 20 × v  (kW)      nếu 337.5 < v < 355
                = 0                        nếu v ≥ 355
```

3. **Trong phiên Race hoặc Sprint tại các sector chỉ định (`C5.2.8.iii`, theo `Art. B7.2`):**
```text
P_ERS_DC_max(v) = 250 kW                   nếu v < 310
                = 1800 − 5 × v   (kW)      nếu 310 ≤ v < 340
                = 6900 − 20 × v  (kW)      nếu 340 ≤ v < 345
                = 0                        nếu v ≥ 345
```

4. **Điều kiện độ bám thấp (`Low Grip`, `C5.2.8.iv`):** áp dụng đường cong riêng trong tài liệu `FIA-F1-DOC-111`.

- **Ý nghĩa cho mô hình:** đây vẫn là **trần**, không phải công suất thực (công suất thực thấp hơn khi cạn pin hoặc khi đội chủ động cắt/superclip). Lưu ý rằng trần `250 kW` theo sector (`C5.2.8.iii`) **chỉ áp dụng trong Race và Sprint**; còn ở mọi phiên Practice và Qualifying, xe được dùng đường cong `Base - Overtake` trên toàn vòng.
- *Nguồn chính thức: FIA 2026 Formula 1 Regulations — Section C [Technical], Issue 19 (25/06/2026), Art. C5.2.7–C5.2.21, kết hợp bảng thông số chặng tại **FIA Document 7 — F1 Power Unit Information to the Teams and PUMs (2026 British Grand Prix, R09)** dưới đây:*

| Điều khoản (`Doc 7 — R09 Silverstone`, vòng `5891 m`) | Quy định áp dụng tại British GP 2026 |
| --- | --- |
| **`Art. C5.2.8` (Đường cong trần ERS-K)** | • **Sprint & Race:** vùng vượt chính dùng `Base - Standard` (khi tắt Overtake) hoặc `Base - Overtake` (khi bật Overtake); các sector ngoại lệ dùng `Alt 1` (`250 kW` dưới `310 km/h`).<br>• **Practice, Sprint Qualifying & Qualifying:** dùng `Base - Overtake` toàn vòng. |
| **`Art. C5.2.8.iii` (Sector áp `Alt 1 = 250 kW` ở Sprint & Race)** | • **`T1 – T4`:** `sLap ∈ [350, 1000] m`<br>• **`T15 – T16`:** `sLap ∈ [4950, 5450] m` |
| **`Art. C5.2.10` (Nạp tối đa mỗi vòng)** | • **Sprint & Race:** `8.0 MJ` (không Overtake) / `8.5 MJ` (có Overtake)<br>• **Sprint Qualifying & Qualifying:** `6.5 MJ`<br>• **Free Practice & Out-laps (ngoài Sprint/Race):** `8.5 MJ` |
| **`Art. C5.12.8` (Tốc độ giảm công suất PU tối đa)** | `Rate Limit = 50 kW/s` (`Power Limited Distance = 3833 m`) |
| **`Art. C5.12.4` (Cho phép cắt công suất đầu pha > 150 kW, tới `350 kW`)** | `T1–T4 [350–1000 m]`, `T6–T7 [1950–2100 m]`, `T15–T16 [4950–5200 m]` *(riêng `[Exit T17: 5550–5750 m]` chỉ áp dụng cho `SQ & Q`)* |
| **`Art. C5.12.5` (Cho phép reset giảm công suất MGU-K)** | `Exit T1 [400–550 m]`, `Exit T9 [3000–3300 m]` *(riêng `[Exit T17–T18: 5650–5900 m]` chỉ cho `SQ & Q`)* |
| **`Art. C5.12.7` (Sector có ngưỡng tốc độ cao hơn)** | `T11–T14 [3700–4150 m]: 300 km/h`, `T18 [5600–5800 m]: 230 km/h` |
| **`Art. B7.2` (Overtake tại Silverstone)** | `Detection Gap = 1.0 s`; `Detection Line = 5560 m (TBC) / L25`; `Activation Line = 5631 m / L26` |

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
> - Pirelli **không công bố `C_rr`** của lốp F1 (dữ liệu bảo mật); mốc ước lượng cộng đồng kỹ thuật cho lốp đua trên mặt đường nhựa nằm quanh **`0.010 – 0.015`**.
> - Tại **Silverstone 2026**, Pirelli chỉ định bộ 3 hợp chất **cứng nhất dải (`C1`, `C2`, `C3`)** — có độ trễ nhớt (*viscoelastic hysteresis*) thấp hơn và tốc độ tăng cản lăn theo độ mòn chậm hơn nhiều so với các hợp chất mềm (`C4`, `C5`).
> - Khi mở X-mode, cả `Cd` và `CL` đều giảm, nên `ΔCd_eff = ΔCd + C_rr × ΔCL`. Với giả định minh họa `CL × A ≈ 3 m²` và downforce giảm 30–40%, phần `C_rr × ΔCL` đóng góp khoảng **0.04 – 0.09 m/s² ở 300 km/h** (ứng với `C_rr = 0.010 – 0.015`, ~5–9% tín hiệu baseline). Phần này **đã nằm trong** `ΔCd_eff`, không cộng thêm: ngay cả khi ước lượng `C_rr` lệch hẳn `0.005` (từ `0.015` xuống `0.010`), đóng góp vào `Δa_X` chỉ lệch `~0.02 – 0.03 m/s²` (`~2 – 3%` tín hiệu) và ta ước lượng trực tiếp đại lượng gộp `k_Z`, `Δk` nên không cần biết số `C_rr` thật của Pirelli.

---

### 3.4. Lực do độ dốc đường đua (`F_grade`)

```text
F_grade = m × g × sin(θ)
a_grade = (m / m_eff) × g × sin(θ) ≈ (m / m_eff) × g × độ_dốc
```

Ví dụ: độ dốc 1% (`sin(θ) ≈ 0.01`) làm thay đổi gia tốc `≈ 0.094 m/s²` (lên dốc giảm gia tốc, xuống dốc tăng gia tốc).

**Dữ liệu thực Silverstone 2026 (`location.z`, phiên Race `11326`):** `z` cùng đơn vị với `x, y` (`coordinate_scale ≈ 9.92` đơn vị/mét). Trong một vòng, `z` dao động `1962 → 2075` (≈ `113` đơn vị ≈ **`11.4 m` chênh cao toàn vòng**), nên độ dốc trên các đoạn thẳng dài chỉ cỡ vài phần nghìn đến `~1%` (`≤ ~0.1 m/s²`) — nhỏ hơn tín hiệu X-mode nhưng không bỏ qua được, và vì cố định theo vị trí trên đường đua nên khử được bằng bản đồ độ dốc theo quãng đường. **Lưu ý:** có `6,388` dòng (`~0.9%`) `z = 0` là giá trị lỗi, phải loại trước khi tính độ dốc.

---

## 4. Mô hình gia tốc đầy đủ & Tín hiệu X-mode kỳ vọng

Gộp tất cả các thành phần (trường hợp chạy độc lập `s_tow = 0`, không gió `v_w = 0`):

```text
a(v) = [ η × (P_ICE + P_ERS(v)) / (m_eff × v) ] - k × v² - (m / m_eff) × C_rr × g - (m / m_eff) × g × sin(θ)
```

Theo **`Art. B7.1.1 (a)–(d)` (Section B [Sporting])**, hệ thống cánh gió điều chỉnh được (`Driver Adjustable Bodywork`, gồm `Front Wing Profiles` tại `Art. C3.10.10` và `RW Flap` tại `Art. C3.11.6`, đều do `FIA Standard ECU` điều khiển) có **3 trạng thái vật lý rời rạc**:

```text
1. Deactivated (Z-mode):         Cánh trước = Corner Mode,   Cánh sau = Corner Mode   →  k_Z
2. Fully Activated (X-mode):     Cánh trước = Straight Mode, Cánh sau = Straight Mode →  k_X   (đường khô)
3. Partially Activated (1 phần): Cánh trước = Straight Mode, Cánh sau = Corner Mode   →  k_P   (chỉ khi Low Grip, k_X < k_P < k_Z)
```

*(Lưu ý: `Art. B7.1.1.d` chỉ định nghĩa duy nhất trường hợp cánh trước mở `Straight Mode` + cánh sau giữ `Corner Mode`, không có chiều ngược lại).*

Trong điều kiện đường khô tiêu chuẩn (chỉ gồm `k_Z` và `k_X`):

```text
k_Z = (ρ × Cd_eff_Z × A) / (2 × m_eff)    (Deactivated / Z-mode)
k_X = (ρ × Cd_eff_X × A) / (2 × m_eff)    (Fully Activated / X-mode)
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
2. **X-mode là chuyển đổi giữa các vị trí cố định theo lệnh tay đua, với sườn dốc chuyển tiếp ≤ 400 ms (*ramp*, không phải *step* tức thời):**
   Theo **`Art. C3.11.6 (c)–(k)` (Section C, Issue 19)** và **`Art. B7.1.1–B7.1.2` (Section B)**:
   - Mỗi cánh chỉ có **đúng 2 vị trí cố định** (`Corner Mode` và `Straight Mode`) do `FIA Standard ECU` điều khiển, độ giảm góc tấn cố định, có chốt cơ khí (*physical stops*) và fail-safe tự trả về `Corner Mode`.
   - Việc chuyển sang `Straight Mode` (toàn phần hoặc một phần) diễn ra **theo lệnh của tay đua** (*following command from the driver* — `B7.1.1.c, d`) sau khi nhận tín hiệu cho phép (`enabled`) từ hệ thống điện tử (`Art. C8.2`) khi vào `Activation Zone` (`B7.1.2.a`). Hệ quả cho Giai đoạn 5 & 7: xe **không thể mở sớm trước vạch `Activation Zone`**, nhưng tay đua **có thể bấm mở trễ hơn vạch một chút** (hoặc không bấm mở).
   - Thời gian chuyển trạng thái tối đa **không vượt quá `400 ms`** (`C3.11.6.d`), đo từ lúc `SECU` phát lệnh đến khi cảm biến vị trí xác nhận đã tới đích (cộng thêm thời gian ổn định luồng khí), nên `Δa_X(t)` tăng theo sườn dốc ngắn rồi mới bão hòa.
3. **Vấn đề khả nhận dạng (Identifiability):**
   Từ telemetry, ta **chỉ ước lượng được hệ số gộp `k_Z` và `Δk`**, không thể tách riêng từng biến `Cd`, `A`, `m_eff`. Các giá trị `Cd`, `A`, `m_eff` ở mục 5 dưới đây chỉ dùng để kiểm tra độ hợp lý vật lý (sanity check), không phải các bậc tự do độc lập để fit mô hình.

---

## 5. Bộ tham số tham chiếu thận trọng (sát Silverstone 2026)

Để tránh đánh giá quá lạc quan khả năng phát hiện, ta chọn bộ tham số **thận trọng** (xe 2026 hẹp hơn, lực cản nền thấp hơn, tính cả nhiên liệu giữa chặng + quán tính quay và không khí mùa hè Silverstone):

| Tham số | Giá trị tham chiếu (Baseline) | Khoảng hợp lý | Ghi chú |
| --- | --- | --- | --- |
| `m` / `m_eff` | 805 / 840 kg | 790 – 900 kg (`m_eff`) | Theo **`Art. C4.1` (Issue 19)**: tối thiểu `724 kg + Nominal Tyre Mass` ở Race/Sprint/Practice (`726 kg + Nominal Tyre Mass` ở Qualifying/Sprint Qualifying; cộng thêm nếu có Heat Hazard), đo với bộ lốp khô (~44 kg → ~768–770 kg, **không gồm nhiên liệu**). Cộng nửa bình nhiên liệu (~35 kg) ≈ 803 kg; cộng quán tính quay (~4%) |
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

Với bộ baseline (`k_Z = 0.000723`, `k_X = 0.000584 m⁻¹`, `m_eff = 840 kg`, `a_roll ≈ 0.14 m/s²`, `η = 0.95`, `P_ICE = 400 kW`, quy đổi `P_ERS = 0.97 × P_ERS_DC` theo `Art. C5.2.21`), giải phương trình cho ba kịch bản chính thức từ `Art. C5.2.8`:

| Kịch bản công suất | `V_max` X-mode | `V_max` Z-mode |
| --- | --- | --- |
| Chỉ ICE (ERS bị cắt hoàn toàn, `P_ERS = 0`) | ≈ 327 km/h | ≈ 305 km/h |
| ICE + ERS theo trần tiêu chuẩn (`Art. C5.2.8.i`, `× 0.97`) | ≈ 342 km/h | ≈ 334 km/h |
| ICE + ERS khi bật Overtake (`Art. C5.2.8.ii`, `× 0.97`) | ≈ 350 km/h | ≈ 346 km/h |

Ví dụ minh họa tại `330 km/h` (`91.67 m/s`), X-mode:

```text
a_resist = 0.000584 × 91.67² + 0.14 ≈ 5.05 m/s²
P_wheel  = 840 × 5.05 × 91.67 ≈ 389 kW      →   P_crank = P_wheel / η ≈ 409 kW
```

`409 kW` tại trục khuỷu chỉ khớp kịch bản **ICE-only**. Theo trần tiêu chuẩn (`C5.2.8.i`), ERS tại 330 km/h vẫn được phép xả `1800 − 5×330 = 150 kW` DC (`0.97 × 150 = 145.5 kW` cơ khí), nên tổng công suất khả dụng tại bánh là `0.95 × (400 + 145.5) ≈ 518 kW`.

**Nhận xét:**
- **Đối chiếu dữ liệu thực Silverstone 2026 (DB):** tốc độ lớn nhất trong `car_data` là `350 km/h` (Race) / `340 km/h` (Sprint); `st_speed` lớn nhất `351` / `340 km/h`, phân vị 90% chỉ `313` / `320 km/h`. Đỉnh `350–351 km/h` khớp đúng `V_max ≈ 350 km/h` của kịch bản X-mode + Overtake, còn `340 km/h` nằm trong khoảng X-mode + ERS tiêu chuẩn (`~342 km/h`). Bộ tham số **không vô lý**, nhưng phép kiểm tra này **chưa xác nhận** từng tham số (xe có thể chưa đạt `V_max` trước khi phanh, và có núp gió).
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
   - **Đo thực trên DB Silverstone 2026:** khoảng cách giữa hai mẫu liên tiếp có trung vị **`Δt ≈ 0.24 s`** (~4.2 Hz) nhưng **không đều** (phân vị 90% là `0.40 s`); tốc độ **100% là số nguyên km/h** (`q = 1 km/h = 0.278 m/s`).
   - Một bậc lượng tử trong sai phân thô tạo ra `Δa ≈ 0.278 / 0.24 ≈ 1.16 m/s²`. Đây là **giá trị đỉnh** của một bước, cùng bậc với toàn bộ tín hiệu X-mode. Nhiễu RMS của sai phân (giả sử sai số lượng tử đều trong ±0.5 km/h và độc lập giữa các mẫu) là:
     ```text
     σ_diff ≈ √2 × (q / √12) / Δt ≈ 0.47 m/s²
     ```
   - Ước lượng độ dốc bằng hồi quy tuyến tính trên `N` mẫu liên tiếp giảm nhiễu mạnh:
     ```text
     σ_a ≈ (q / √12) × √( 12 / (N × (N² − 1)) ) / Δt
     ```

     | `N` | Độ dài cửa sổ `(N − 1) × Δt` | Độ trễ lọc nhân quả (~nửa cửa sổ) | `σ_a` |
     | --- | --- | --- | --- |
     | 4 | ~0.72 s | ~0.36 s | 0.15 m/s² |
     | 5 | ~0.96 s | ~0.48 s | 0.11 m/s² |
     | 8 | ~1.68 s | ~0.84 s | 0.05 m/s² |
     | 10 | ~2.16 s | ~1.08 s | 0.04 m/s² |

   - Kết luận: nhận xét *"càng nhanh càng dễ tách khỏi nhiễu"* chỉ đúng với nhiễu vật lý nền. Với nhiễu lượng tử, cửa sổ làm mượt ~1–1.7 s đưa nhiễu xuống 0.05–0.11 m/s² (~5–20% tín hiệu 0.5–1.0 m/s²), đổi lại độ trễ lọc ~0.5–0.85 s, vẫn còn biên cho mục tiêu ≤ 2 giây. Các con số trên dùng `Δt` trung vị và giả định nhiễu độc lập; do lấy mẫu không đều, Giai đoạn 3–4 phải dùng timestamp thực của từng mẫu (hồi quy theo thời gian thực / Savitzky–Golay trên lưới đã nội suy / Kalman) thay vì `Δt` cố định.

2. **Núp gió (`slipstream / tow`):**
   ```text
   Δa_tow(v) = s_tow(gap) × k_Z × v²
   ```
   Có **đúng dạng `v²`** và cùng bậc độ lớn (10–30% của `k_Z × v²`) như X-mode.

3. **Thay đổi công suất cơ `ΔP` tại trục khuỷu** (bật/tắt ERS, clipping hoặc ramp-down):
   ```text
   Δa_P = η × ΔP / (m_eff × v)
   ```
   Ngược chiều quy luật tốc độ với X-mode (`1/v` thay vì `v²`), nhưng biên độ rất lớn: tại 300 km/h với `η = 0.95`, thay đổi `100 kW` cơ khí tạo ra `Δa_P ≈ 1.36 m/s²` (hoặc `100 kW` điện DC đẩy xe → `97 kW` cơ khí theo `Art. C5.2.21` → `≈ 1.32 m/s²`) — lớn hơn cả tín hiệu X-mode baseline!
   - Thu hồi điện kiểu *superclip* có đỉnh `-350 kW` DC (`Art. C5.2.7`), rút `350 / 0.97 ≈ 360.8 kW` cơ khí khỏi trục khuỷu (`Art. C5.2.21`): quy đổi về bánh xe tương ứng `Δa_P ≈ 4.9 m/s²` ở 300 km/h so với mức `P_ERS = 0`, gấp ~5 lần tín hiệu X-mode.
   - Ramp-down tiêu chuẩn (`C5.2.8.i`) đổi công suất `5 kW` DC mỗi km/h (≈ 18 kW DC/s khi `a ≈ 1 m/s²`). Đây là hàm tất định của `v` nên khử được bằng mô hình. Ngoài ra, theo thông tin trích xuất từ **FIA Document 7 — Power Unit Information (British GP 2026)**, tốc độ giảm công suất bộ động lực tối đa (`Maximum PU Power Reduction Rate`, `Art. C5.12.8`) tại Silverstone được giới hạn ở **`50 kW/s`** — nghĩa là các pha giảm công suất tự động diễn ra theo sườn dốc thoải (`|da_P / dt| ≤ ~0.66 m/s³` ở 300 km/h), giúp phân biệt tốt hơn với sườn tăng nhanh (`≤ 0.4 s`) khi mở X-mode.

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

6. **Tương quan giữa các nguồn nhiễu:** Overtake Mode (giữ `350 kW` DC tới `337.5 km/h` theo `Art. C5.2.8.ii`) và núp gió `s_tow` cùng xuất hiện khi xe bám sát xe trước (theo điều kiện `Art. B7.2`). Hai nguồn này có dấu cùng chiều (đều làm tăng gia tốc) và cùng phụ thuộc `gap`, nên không thể coi là nhiễu độc lập khi Monte Carlo ở Giai đoạn 6; cần lấy mẫu chung theo `gap`.

---

## 7. Tích hợp dữ liệu thời tiết & khoảng cách từ OpenF1

> **Trạng thái dữ liệu (ETL):** Pipeline và schema trong [schema.sql](schema.sql) / [schema.md](schema.md) **đã hoàn thiện và nạp đầy đủ 4 bảng `/v1/weather`, `/v1/race_control`, `/v1/intervals`, `/v1/stints`** vào PostgreSQL cho cả hai phiên Silverstone 2026 (`Sprint 11321` và `Race 11326`). Chi tiết số bản ghi ở mục 10.2.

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
- **`rainfall` (0 hoặc 1) & điều kiện `Low Grip`:** dùng để gắn cờ điều kiện ướt ở Giai đoạn 4–5. Đã xác nhận đầy đủ từ **Section B (`Art. B7.1.1.d–e`, `B7.1.2.b`, `B7.2.1.g`, `B7.2.2.d`)** và bảng `straight_zones` trong DB ([schema.md](schema.md)):
  - **Cánh gió khi `Low Grip` (`Art. B7.1.2.b`):** **chỉ cho phép `partial activation`** (chỉ cánh trước mở `Straight Mode`, cánh sau giữ khóa ở `Corner Mode` theo `B7.1.1.d`) và chỉ bên trong các **`Low Grip Activation Zones`** được chỉ định.
  - **Công suất khi `Low Grip` (`Art. B7.2.2.d` & `B7.2.1.g`):** **`Overtake` bị tắt hoàn toàn** (`B7.2.2.d`), loại bỏ nhiễu `350 kW` tới `337.5 km/h` (`Boost mode` chỉ được dùng ở mức ngăn giảm công suất yêu cầu tối đa theo `B7.2.1.g.i`, và khóa reset `power reduction` theo `B7.2.1.g.ii`).
  - **Áp vào Silverstone 2026 (`straight_zones` trong DB):** khi `low` grip, các vùng `A1 (115 m)`, `A2 (115 m)`, `A4 (125 m)` lùi điểm kích hoạt sâu hơn và chỉ có tín hiệu mở cánh trước `Δk_partial = k_Z − k_P < Δk_full`; riêng **vùng `A3` (sau cua 7) có `low_grip_offset_m = NULL`** nên cả hai cánh bắt buộc đóng (`Deactivated`, `Δk = 0`) — tạo ra vùng đối chứng âm hoàn toàn sạch!
- **`/v1/race_control` & quy tắc bật/tắt `Overtake` (`Art. B7.2.2`):** Silverstone 2026 không có bản tin về Straight Mode, nhưng có `OVERTAKE ENABLED` / `OVERTAKE DISABLED`, khớp chính xác với **`Art. B7.2.2`**:
  - Bật sẵn trước phiên tính giờ vòng `LTCS` (`a`), nhưng **tắt trước khi xuất phát / xuất phát lại phiên đua `TTCS`** cho đến khi xe dẫn đầu qua `Detection Line` lần đầu (`b`).
  - **Tắt khi có Safety Car** cho đến khi tất cả xe qua vạch đích sau khi Safety Car vào pit (`c`), **tắt khi Low Grip** (`d`), hoặc tắt/bật theo quyết định an toàn của Race Director (`e`).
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
3. **Dùng tập đối chứng âm thực tế:** so sánh cùng đoạn thẳng, cùng tốc độ trong điều kiện không mở cánh để kiểm chứng mô hình `a_Z`. *Lưu ý theo `Art. B7.1.2.b`:* trong điều kiện `Low Grip`, các vùng `Low Grip Activation Zones` (`A1, A2, A4` ở Silverstone) vẫn cho phép mở cánh trước (`partial activation`, `Δk_partial > 0`); muốn có đối chứng âm sạch tuyệt đối ở `Low Grip` phải lấy các đoạn không có vùng kích hoạt hoặc bị tắt `low_grip_offset_m = NULL` (như vùng `A3` ở Silverstone).
4. **Mô phỏng Monte Carlo ở Giai đoạn 6:** lấy mẫu đồng thời trên toàn bộ không gian tham số (`k_Z`, `Δk`, gió, `s_tow`, `ΔP`, độ trễ cơ cấu, nhiễu lượng tử hóa) thay vì chỉ quét đơn biến `ΔCd`.

### 8.1. Trạng thái sẵn sàng cho Giai đoạn 3 (kiểm tra ngày 20/12/2026)

**Kết luận: mô hình vật lý đã đủ để bắt đầu Giai đoạn 3**, với điều kiện Giai đoạn 3 ước lượng đường cơ sở Z-mode **từ dữ liệu** chứ không tính thuần từ công thức (vì `P_ICE(t)`, `P_ERS(t)` không quan sát được).

| Hạng mục | Trạng thái |
| --- | --- |
| Phương trình động lực học dọc, tham số nhận dạng `k_Z`, `Δk` | Đủ. Toàn bộ con số ở mục 3–6 đã tính lại và khớp |
| Luật FIA (bản Issue trước Silverstone + Doc 6 & Doc 7 R09) | **Đủ 100% nguồn chính thức:** C3.11.6, C4.1, C5.2, B7.1, B7.2, Circuit Map (`Doc 6`) & Power Unit Information (`Doc 7`) |
| Đối chiếu dữ liệu thực (DB) | `V_max` model khớp tốc độ đỉnh 350–351 km/h; `ρ` khớp thời tiết; `z` dùng được cho độ dốc; `Δt` và độ phân giải tốc độ đã đo thật; tọa độ `sLap` khớp đúng `5891.0 m` |
| Data cần cho Giai đoạn 3 | `car_data`, `location`, `laps`, `straight_zones` của Sprint (`11321`, 17 vòng) và Race (`11326`, 52 vòng) đã có trong DB |

**Bản đồ đối chiếu 4 vùng mở cánh (`Doc 6`) với các cửa sổ ngoại lệ công suất (`Doc 7`) trên trục `sLap [0..5891 m]` của DB:**
- **`A1` (Hamilton Straight):** kích hoạt tại `5791 m` (`low`: `5841 m`) → qua vạch đích `0 m` → tới `350 m` (~`450 m` đường chạy sạch ở chế độ `Base 350 kW` trước khi chạm cửa sổ `T1–T4 [350–1000 m]` của `Alt 1` & `C5.12.4`).
- **`A2` (Wellington Straight):** kích hoạt tại `1292 m` (`low`: `1361 m`) → tới `1950 m` (~`658 m` đường chạy sạch ở `Base 350 kW` trước vùng phanh `T6–T7 [1950–2100 m]` của `C5.12.4`).
- **`A3` (National Pits Straight):** kích hoạt tại `2358 m` (`low`: tắt `NULL`) → tới `3000 m` (~`642 m` đường chạy sạch ở `Base 350 kW` trước `Exit T9 [3000–3300 m]` của `C5.12.5`; không dính `Alt 1`).
- **`A4` (Hangar Straight):** kích hoạt tại `4231 m` (`low`: `4293 m`) → tới `4950 m` (~`719 m` đường chạy sạch ở `Base 350 kW` trước vùng phanh `T15–T16 [4950–5450 m]` của `Alt 1` & `C5.12.4`).

*Hệ quả rất thuận lợi cho Giai đoạn 3:* tại **điểm bắt đầu mở cánh và suốt đoạn tăng tốc chính của cả 4 vùng `A1–A4`** trong Sprint & Race, xe đều nằm ngoài các cửa sổ cắt giảm đột ngột `350 kW` (`C5.12.4`), ngoài cửa sổ `Alt 1 (250 kW)` (`C5.2.8.iii`), và bị ràng buộc tốc độ giảm công suất êm `≤ 50 kW/s` (`C5.12.8`).

**Việc cần làm ngay khi vào Giai đoạn 3:**
1. **Lấy `race_control` của hai phiên** (gọi API trực tiếp lúc phân tích cũng được, chưa cần đưa vào ETL) để che các khoảng Safety Car và biết khi nào Overtake bị tắt. `weather` ảnh hưởng `ρ` chỉ ~1–2% trong một phiên nên có thể dùng hằng số `1.18`.
2. **Che (mask) các đuôi đoạn thẳng từ mốc ngoại lệ `Doc 7` trở đi:** cắt cửa sổ phân tích đoạn thẳng tại `350 m` (`A1`), `1950 m` (`A2`), `3000 m` (`A3`), `4950 m` (`A4`) để không lẫn pha cắt điện `C5.12.4` / phanh vào cua.
3. **Loại các dòng `location.z = 0`** và xử lý lấy mẫu không đều (`Δt` 0.24–0.40 s) bằng timestamp thật.
4. **Tận dụng mốc `Activation Zone` làm điểm chia trước/sau:** theo `B7.1.2.a` và `C3.11.6.j`, đoạn thẳng trước vạch bắt đầu vùng chắc chắn là Z-mode. Đoạn này cho đường cơ sở ngay trên cùng vòng, cùng xe, cùng trạng thái ERS gần nhất, nên giảm đáng kể cả sai số `δk_Z × v²` lẫn sai số công suất so với một đường cơ sở toàn cục.

---

## 9. Tài liệu tham khảo

- **Joseph Katz** — *Race Car Aerodynamics: Designing for Speed* (nền tảng công thức `Cd`, `CL`, `CdA`, động lực học dọc).
- **Simon McBeath** — *Competition Car Aerodynamics* (số liệu thực nghiệm và đánh đổi drag vs downforce).
- **Adrian Newey** — *How to Build a Car* (trực giác thiết kế khí động học F1).
- **Willem Toet** — chuỗi bài viết kỹ thuật trên LinkedIn / *Racecar Engineering* (slipstream/tow, dirty air, ảnh hưởng của gió).
- **FIA 2026 Formula 1 Regulations — Section C [Technical], Issue 19 (25 June 2026)** — đã đối chiếu trực tiếp `Art. C3.11.6` (Rear Wing Adjuster System: `Corner Mode` / `Straight Mode`, ≤ 400 ms), `Art. C4.1` (khối lượng tối thiểu `724 / 726 kg + Nominal Tyre Mass`), và `Art. C5.1–C5.2` (lưu lượng năng lượng nhiên liệu `3000 MJ/h`, trần MGU-K `350 kW` DC, 4 chế độ đường cong `C5.2.8.i–iv`, giới hạn nạp `8.5 / 7 / 5 (+0.5) MJ`, hiệu suất điện↔cơ `0.97` tại `C5.2.21`).
- **FIA 2026 Formula 1 Regulations — Section B [Sporting]** — đã đối chiếu trực tiếp `Art. B7.1.1–B7.1.2` (`Driver Adjustable Bodywork`: 3 trạng thái `Deactivated` / `Fully Activated` / `Partially Activated`, kích hoạt theo lệnh tay đua trong `Activation Zone`, chỉ cho phép mở cánh trước khi `Low Grip`) và `Art. B7.2.1.g` & `Art. B7.2.2` (bật/tắt `Overtake` ở `LTCS`/`TTCS`/Safety Car/`Low Grip`, quy định `Boost` khi `Low Grip`).
- **FIA British Grand Prix 2026 Event Documents (02 July 2026):** `Document 6` (*Circuit Map v2 — Straight Mode & Overtake zones*) và `Document 7` (*F1 Power Unit Information to the Teams and PUMs — R09 Silverstone*: bảng giới hạn `C5.2.8`, `C5.2.10`, `C5.12.4`, `C5.12.5`, `C5.12.7`, `C5.12.8`, `B7.2`).
- **Nguồn phụ trợ cho bối cảnh điều chỉnh giữa mùa 2026:** [FIA — Refinements to the 2026 regulations](https://fia.com/news/refinements-2026-fia-formula-1-regulations-agreed-all-stakeholders), [formulakite.org — MGU-K harvesting](https://formulakite.org/tech/how-red-bulls-2026-ford-power-unit-mgu-k-harvesting-works/).
- **KYLE.ENGINEERS**, **Chain Bear**, **Driver61** (YouTube) — trực quan hóa dòng khí, drag, slipstream và active aero.

---

## 10. Nguồn dữ liệu & tài liệu cần bổ sung

### 10.1. Data đã có trong DB, chỉ cần khai thác

| Data | Dùng cho | Ghi chú |
| --- | --- | --- |
| `straight_zones`, `straight_coordinates` | Tọa độ vùng kích hoạt FIA cho cả `normal` và `low` grip | Đã nạp bản đồ FIA British GP 2026 v2 (`A1–A4`; vùng `A3` tắt hoàn toàn khi `low` grip) |
| `location.z` + chiều dài cung theo `x, y` | Độ dốc `θ` từng đoạn thẳng | Đã xác nhận: cùng đơn vị `x, y` (~9.92 đơn vị/m), chênh cao toàn vòng ~11.4 m; loại ~0.9% dòng `z = 0` |
| `location` của tất cả xe cùng lúc | `gap` tới xe trước cho `s_tow(gap)` | Chi tiết hơn `/v1/intervals` |
| `laps.i1_speed`, `i2_speed`, `st_speed` | Đối chiếu kiểm tra `V_max` (mục 5) | |
| `car_data.throttle`, `brake` | Chọn đoạn nhả ga để hiệu chuẩn `k_Z` (mục 8) | |
| `car_data.drs` | — | **Không có giá trị trong năm 2026**, không dùng được |

### 10.2. Dữ liệu bổ sung từ OpenF1 (ETL — ĐÃ HOÀN THIỆN)

Đã cập nhật schema ([schema.sql](schema.sql), [schema.md](schema.md), Drizzle `web/server/db/schema.ts`), ETL (`server/etl/pipeline.py`, `server/db/load.py`) và nạp vào PostgreSQL cho cả hai phiên Silverstone 2026 (`11321` Sprint & `11326` Race):

| Bảng / Endpoint | Số bản ghi (`11321` / `11326`) | Dùng cho | Lưu ý schema & giới hạn |
| --- | --- | --- | --- |
| `race_control` (`/v1/race_control`) | `95` / `250` | Khoảng `OVERTAKE ENABLED/DISABLED`, `VSC` / `SAFETY CAR`, cờ | PK `(session_key, event_index)` để giữ nguyên nhiều sự kiện cùng giây (ví dụ `SAFETY CAR DEPLOYED` và `OVERTAKE DISABLED`) |
| `weather` (`/v1/weather`) | `79` / `156` | `ρ(t)`, gió, `rainfall` (mục 7) | PK `(session_key, timestamp)`; ~1 phút/mẫu, đo tại 1 điểm |
| `intervals` (`/v1/intervals`) | `9,414` / `28,253` | Kiểm tra chéo `gap` tính từ `location` | PK `(session_key, driver_number, timestamp)`; tách số giây (`gap_to_leader_s`, `interval_s`) và số vòng bị bắt (`*_laps` từ chuỗi `+N LAP(S)`) |
| `stints` (`/v1/stints`) | `24` / `73` | Hợp chất lốp (`HARD`/`MEDIUM`/`SOFT`) và tuổi lốp | PK `(session_key, driver_number, stint_number)` |

### 10.3. Data bên ngoài (chỉ để xác nhận OpenF1)

- **METAR sân bay gần Silverstone** (lưu trữ miễn phí: Iowa State IEM ASOS): so `pressure` của OpenF1 với QNH để biết là áp suất trạm hay áp suất quy về mực nước biển.
- **Open-Meteo Historical API / ERA5**: đối chiếu thô nhiệt độ, áp suất, gió theo giờ.

### 10.4. Văn bản FIA cần đọc trực tiếp

Tải tại fia.com → Regulations → FIA Formula One World Championship → 2026. **Nguyên tắc chọn phiên bản (*issue*):** do luật 2026 sửa đổi giữa mùa, bộ dữ liệu mẫu Silverstone 2026 (03–05/07/2026) chỉ đối chiếu theo **bản *issue* mới nhất có hiệu lực ngay TRƯỚC chặng Silverstone** (ví dụ Section C — Issue 19 ngày 25/06/2026), không lấy các bản sửa đổi ban hành sau chặng này. *(Khi mở rộng sang chặng khác ở Giai đoạn 7 thì chọn đúng bản issue có hiệu lực tại thời điểm diễn ra chặng đó).*

| Văn bản | Thay cho giả định nào trong file | Trạng thái hiện tại |
| --- | --- | --- |
| **Section C — Technical Regulations (Issue 19, 25/06/2026), Art. C5.2** | Đường cong ramp-down ERS, Overtake Mode, superclip 350 kW, hiệu suất điện↔cơ 0.97, lưu lượng nhiên liệu 3000 MJ/h (mục 2, 3.1, 5, 6.2) | **ĐÃ ĐỐI CHIẾU CHÍNH THỨC** (`C5.2.3–C5.2.21`). Toàn bộ mâu thuẫn nguồn thứ cấp đã được giải quyết |
| **Section C — Technical Regulations (Issue 19), Art. C3.11.6** | Cơ cấu cánh sau (`Corner Mode` / `Straight Mode`), 2 vị trí cố định nhị phân, thời gian chuyển ≤ 400 ms (mục 4) | **ĐÃ ĐỐI CHIẾU CHÍNH THỨC** cho cánh sau (`C3.11.6`). *(Phần điều khoản tương ứng của cánh trước trong `Art. C3` có thể kiểm tra thêm nếu cần)* |
| **Section C — Technical Regulations (Issue 19), Art. C4.1** | Khối lượng tối thiểu xe `m` (mục 5) | **ĐÃ ĐỐI CHIẾU CHÍNH THỨC**: `724 kg + Nominal Tyre Mass` (`726 kg + Nominal Tyre Mass` ở Qualifying / Sprint Qualifying) |
| **Section B — Sporting Regulations, Art. B7.1.1–B7.1.2** | 3 trạng thái cánh gió (`Deactivated`, `Fully Activated`, `Partially Activated` = chỉ mở cánh trước), kích hoạt theo lệnh tay đua, quy tắc `Low Grip` (mục 4, 7.2, 8) | **ĐÃ ĐỐI CHIẾU CHÍNH THỨC** (`B7.1.1–B7.1.2`) |
| **Section B — Sporting Regulations, Art. B7.2.1.g & B7.2.2** | Quy tắc bật/tắt Overtake (`LTCS`, `TTCS`, Safety Car, `Low Grip`) và Boost khi `Low Grip` (mục 7.2) | **ĐÃ ĐỐI CHIẾU CHÍNH THỨC** (`B7.2.1.g`, `B7.2.2`) |
| **Section B — Sporting Regulations, Art. B7.2 (Overtake tại Silverstone)** | Ngưỡng `Detection Gap = 1.0 s`, `Detection Line = 5560 m`, `Activation Line = 5631 m` | **ĐÃ ĐỐI CHIẾU CHÍNH THỨC** qua bảng `OVERTAKE (Art. B7.2)` trong `Document 7` |
| **Tài liệu kỹ thuật phụ trợ của FIA** (`FIA-F1-DOC-034`, `DOC-058`, `DOC-111`) | Cơ sở giới hạn năng lượng vòng đua (`DOC-034`), nhiên liệu & định nghĩa Boost mode (`DOC-058`), đường cong ERS Low Grip (`DOC-111`) | Tài liệu nội bộ FIA gửi các đội, không công khai; không cần cho hai phiên khô `11321` & `11326` |
| **FIA Document 6 & Document 7 — British GP 2026** (02/07/2026) | Vùng active aero (`Doc 6`) và toàn bộ cửa sổ mét công suất PU (`Doc 7: F1 Power Unit Information — R09`) | **ĐÃ ĐỐI CHIẾU CHÍNH THỨC CẢ HAI** (`Doc 6` & `Doc 7`), đã ánh xạ khớp lên trục `5891.0 m` trong DB |

> **Lưu ý về con số "giảm 55% lực cản, 30% downforce"** trong thông cáo FIA công bố luật 2026 (6/2024): đây là so sánh **xe 2026 với xe thế hệ trước**, không phải chênh lệch giữa Z-mode và X-mode. Không dùng trực tiếp để suy ra `ΔCd`.

### 10.5. Tài liệu kỹ thuật cho `Cd`, `CL`, `C_rr`

- Luận văn / bài báo CFD về xe F1 thế hệ 2022+ (ví dụ các nhóm ở Politecnico di Milano, UPC, University of Dayton): cho bậc độ lớn của lực cản và downforce từng bộ phận. Lưu ý đây là mô hình CAD đơn giản hóa của luật 2022, không phải xe 2026.
- Pirelli (thông cáo kỹ thuật lốp 2026): kích thước lốp 275 / 375 mm, đường kính giảm 15 / 10 mm, vẫn vành 18 inch. `C_rr` không được công bố (dùng khoảng ước lượng kỹ thuật `0.010 – 0.015`; chặng Silverstone dùng dải cứng `C1, C2, C3` nên cản lăn ổn định).

### 10.6. Kiểm chứng bằng video (Giai đoạn 9 — phương án TV360)

Dự kiến sử dụng **video bản phát chặng đua chính `Race` (và `Sprint` nếu còn VOD) trên TV360** kết hợp với dữ liệu `Race` (`session_key = 11326`) và `Sprint` (`session_key = 11321`) đã nạp sẵn trong PostgreSQL:
- **Phạm vi đánh giá:** gán nhãn trên các cửa sổ cắt cảnh **camera onboard** nhìn rõ trạng thái cánh (ước tính thu được `~15 – 40` sự kiện, độ mịn 25/50 fps = `20–40 ms/khung hình`); đồng bộ thời gian độc lập với mô hình gia tốc qua mốc đèn xuất phát (*lights out*), bảng vòng đua và nhịp hạ số `n_gear` khi phanh gấp (`±0.1 – 0.3 s`).
- **Kiểm soát thiên lệch chọn mẫu (*selection bias*):** do đạo diễn truyền hình hay cắt onboard lúc hai xe rượt đuổi, khi báo cáo V1b sẽ **phân tầng mẫu theo `gap`** (tính từ bảng `location`) và trạng thái `OVERTAKE DISABLED` (vòng đầu / sau Safety Car):
  - *Nhóm đường thoáng (`gap > 2.0 s` hoặc đang khóa Overtake):* đánh giá độ trễ và độ chính xác cơ sở.
  - *Nhóm bám đuổi (`gap ≤ 1.5 s`, có `tow` / `Overtake`):* đánh giá khả năng kháng nhiễu thực chiến.
- Giai đoạn 7 (đối chiếu vùng FIA `A1–A4`) không cần video nên thực hiện trước Giai đoạn 9.
