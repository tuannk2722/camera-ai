# Biên bản M0 · Probe RTSP tổng hợp

Ngày 03/12/2026, Codex chạy bộ test trên Windows x64, CPython 3.14, PyAV 19.0.2, FFmpeg 9.0.2 và MediaMTX 1.22.0. Nguồn phát là fixture tổng hợp của repo, qua loopback. Gateway dùng file secret tạm cấp riêng cho tài khoản chạy và SQLite mới. Lệnh tái lập nằm trong [README](../../README.md).

| Yêu cầu và phạm vi | Kết quả | Bằng chứng |
|---|---|---|
| CAM-01 / AC-03 · Đọc hình | PASS | CLI nhận snapshot từ gateway sau khi giải mã qua UDP ở kích thước 64 × 48. Luồng TCP có frame và trace. [Test nguồn tổng hợp](../../tests/test_rtsp_loopback.py) |
| CAM-02 / AC-04 · Cấu hình transport | PASS | UDP trên camera thứ hai hoạt động khi probe TCP đang chạy. Yêu cầu đổi transport trên cùng nguồn đang mở nhận 409. |
| CAM-03 / AC-05 · Mất liên tục | PASS | Dừng rồi mở lại publisher tạo epoch mới với sequence 1. Peer im lặng khi mở trả OPEN_TIMEOUT. Chặn dữ liệu sau frame đầu trả READ_TIMEOUT. Hủy job lúc mở giải phóng kết nối. [Test timeout và hủy](../../tests/test_rtsp.py) |
| API-01 / AC-41 · Lỗi và quyền dữ liệu M0 | PASS | HTTP 401 từ nguồn RTSP được phân loại AUTH_FAILED. Ref chưa cấp kết thúc với SOURCE_UNAVAILABLE. File cho phép tài khoản khác đọc bị từ chối. URI tổng hợp và token không xuất hiện trong log gateway hoặc file DB đã kiểm. |
| HIL camera tại nhà | NOT_RUN | Chưa có thiết bị và firmware được chỉ định cho lần đo. Khả năng vận hành trên camera thật cần biên bản riêng. |

Bộ hồi quy có 15 test đạt khi bật `CAMERA_AI_TEST_MEDIAMTX`. Kiểm dependency, OpenAPI, JSON Schema, liên kết tài liệu và 41 cặp SRS/AC đạt. Test loopback cần FFmpeg và MediaMTX; CI mặc định chạy các test còn lại.
