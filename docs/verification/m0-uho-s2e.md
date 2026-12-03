# M0 · Thử luồng RTSP trên Uho-S2E tại nhà

Người vận hành chạy CLI trên laptop Windows x64 ngày 03/12/2026, tại commit `949be75`, CPython 3.14.10. Ảnh màn hình thông tin thiết bị xác nhận model `Uho-S2E`, firmware `GIHOS-B2101.9.5.C00015.240924`. Camera kết nối qua Wi-Fi. Bằng chứng gồm đầu ra CLI, metadata PyAV và quan sát của người vận hành trên điện thoại. Ảnh gốc, thông tin đăng nhập và URI riêng thuộc máy chủ nhà. Phiên bản PyAV cài trên laptop chưa được ghi trong đầu ra.

## Kết quả đã đo

Gateway báo `alive`. Replay trả `SUCCEEDED / END_OF_FILE` với 24 frame 64 × 48 và 0 frame lỗi. Người vận hành cũng đã xem được luồng chính trong VLC. Với camera thật, gateway nhận nguồn qua alias `secret://entry`.

| Bắt đầu (UTC) | Luồng chính | Kết quả | Frame hợp lệ / lỗi | Kích thước giải mã | Frame đầu (ms) | Thời lượng thực (ms) |
|---|---|---|---:|---|---:|---:|
| 09:30:21 | UDP, 30 s | SUCCEEDED / DURATION_REACHED | 442 / 0 | 1920 × 1080 | 1900,72 | 30008,85 |
| 09:30:51 | TCP, 30 s | SUCCEEDED / DURATION_REACHED | 442 / 0 | 1920 × 1080 | 1924,88 | 30005,86 |
| 09:31:45 | UDP, 90 s | SUCCEEDED / DURATION_REACHED | 1341 / 0 | 1920 × 1080 | 1940,55 | 90012,08 |

**CAM-01 / AC-03 · PASS cho đọc và giải mã luồng chính trên thiết bị này.** Lượt UDP 90 s đạt trung bình 14,90 frame/s tính cả thời gian mở nguồn. Ba snapshot cuối cho biết số tổng. Kiểm thứ tự và khoảng cách thời gian giữa từng frame trên camera thật cần trace. Các file kết quả người vận hành đã ghi tại nhà là `udp.json`, `tcp.json` và `app-cung-xem.json`. File cuối lưu snapshot của lượt UDP 90 s. Quan sát trên điện thoại được ghi riêng dưới đây.

PyAV mở qua TCP và đọc được metadata của cả hai luồng. Luồng chính `/media/video1` khai báo HEVC, 1920 × 1080, 15/1 fps. Luồng phụ `/media/video2` khai báo HEVC, 640 × 360, 18/1 fps. Mỗi luồng có một stream âm thanh. Giải mã frame luồng phụ và phát âm thanh chưa được đo.

**CAM-02 / AC-04 và API-01 / AC-41 · PASS cho hủy độc lập hai probe TCP.** Hai job dùng cùng camera, alias và transport. Job bắt đầu lúc 09:51:53.254890 UTC có 48 frame khi đang chạy, sau đó trả `CANCELLED / OPERATOR_CANCELLED` ở 55 frame. Job bắt đầu lúc 09:51:53.644876 UTC vẫn trả `SUCCEEDED / DURATION_REACHED` sau 12 s với 178 frame. Cả hai ghi 0 frame lỗi. Số kết nối vật lý trên camera chưa được đếm. Preview và AI dùng chung nguồn trên thiết bị này còn ở trạng thái `NOT_RUN`. [Ma trận nghiệm thu](../spec/VERIFICATION.md)

**CAM-02 / AC-04 · FAIL cho xem đồng thời bằng app hãng trong lần thử này.** Khi máy tính đang đọc một luồng, app trên điện thoại chờ ở trạng thái Connecting rồi báo Disconnected. Sau khi người vận hành dừng luồng trên máy tính, app xem lại bình thường. Phần mềm đọc trên máy tính, transport và số kết nối trong lần thử này chưa được ghi nhận. Nguyên nhân và giới hạn số client của camera vẫn chưa xác định.

**CAM-03 / AC-05 · NOT_RUN trên Uho-S2E.** Người vận hành xác nhận chưa gây gián đoạn để đo phục hồi. Phép thử reconnect đã đạt trên nguồn RTSP tổng hợp có biên bản riêng. [Biên bản loopback](m0-rtsp.md)
