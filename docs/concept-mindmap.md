# Ý tưởng dự án — Active Aero Detection

## Pain point

Từ mùa giải F1 2026, xe đua bắt đầu dùng hệ thống cánh gió chủ động (active aero), nhưng nguồn dữ liệu công khai như [OpenF1](https://github.com/br-g/openf1/issues/479) (kho lưu trữ dữ liệu đua F1 từ năm 2015) hiện không ghi lại lúc nào cánh gió đang đóng hay mở. Dự án này tìm cách nhận diện trạng thái đó chỉ từ dữ liệu chạy xe.

```text
Phát hiện trạng thái cánh gió chủ động (active aero) trên xe F1 2026
│
├── Chuyện gì đang diễn ra trên xe
│   ├── Xe F1 2026 được phép thay đổi trạng thái cánh gió tuỳ theo vị trí trên đường đua
│   ├── Lúc vào cua, cánh gió được đóng lại để ép xe bám chặt mặt đường
│   └── Lúc ra đến đoạn thẳng, cánh gió được mở cho đỡ cản gió và chạy nhanh hơn
│
├── Bài toán thú vị nằm ở đâu
│   ├── Dữ liệu cuộc đua công khai không hề ghi lại lúc nào cánh đóng hay mở
│   ├── Khi cánh mở ở tốc độ cao, xe sẽ tăng tốc nhanh hơn bình thường một chút
│   ├── Dự án tìm cách nhận ra đúng thời điểm đó chỉ từ dữ liệu chạy xe
│   └── Cái khó là phải tách nó ra khỏi nhiều yếu tố gây nhiễu khác
│       ├── Gió ngoài trời làm lực cản thay đổi liên tục
│       ├── Núp gió phía sau xe khác khiến xe tăng tốc nhanh hơn
│       ├── Tay đua thay đổi lực máy hoặc cách đạp ga
│       └── Độ dốc của từng đoạn đường trên sân đua
│
├── Làm sao biết kết quả là thật chứ không phải đoán mò
│   ├── Đối chiếu với các đoạn thẳng mà luật cho phép mở cánh
│   ├── So sánh lại với video thực tế quay từ camera gắn trên xe
│   └── Phân biệt rõ lúc nào đủ cơ sở để kết luận và lúc nào chưa chắc chắn
│
└── Điều khiến người không xem F1 thấy tò mò
    ├── Thấy các nguyên lý vật lý thật sự vận hành đằng sau tốc độ của xe đua
    └── Muốn khám phá thêm sự khác nhau giữa từng tay đua và từng đường đua
```
