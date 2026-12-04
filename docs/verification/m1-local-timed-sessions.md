# M1 · Phiên quan sát cục bộ có thời hạn

Ngày 04/12/2026, Codex kiểm phần `TIMED` của SES-01 / AC-07 trên Windows AMD64, CPython 3.14.2, SQLite 3.50.4, FastAPI 0.165.0 và PyAV 19.0.2. Gateway chạy trên loopback với token và thư mục SQLite tạm. Cấu hình là `synthetic-fixture-v1`, hợp đồng quản trị 0.1.0 và schema phiên SQLite v1. Dữ liệu nguồn là fixture FFV1 64 × 48 của repo. [Thiết kế đã duyệt](../superpowers/specs/2026-12-04-m1-local-timed-sessions-design.md)

| Phạm vi | Kết quả | Quan sát |
|---|---|---|
| SES-01 / AC-07 · Bật, xem và dừng | PASS | Từng lệnh chạy ở tiến trình CLI riêng. Dừng sớm trả `OPERATOR_STOPPED`. Lặp STOP cho ID cũ khi phiên mới đang chạy giữ đúng trạng thái của cả hai. [CLI](../../tests/test_session_cli.py) · [HTTP](../../tests/test_http.py) |
| SES-01 / AC-07 · Deadline | PASS | Ngay trước hạn, phiên còn active. Tại đúng hạn, STOP trả `DURATION_REACHED` và thời điểm kết thúc bằng deadline gốc. Bộ định giờ ghi SQLite ngay cả khi operator không poll. [Kiểm thời gian](../../tests/test_sessions.py) |
| SES-01 / AC-07 · Mất tiến trình | PASS | Sau khi ngắt tiến trình gateway và mở lại cùng thư mục, retry khóa cũ trả cùng ID, `STOPPED / GATEWAY_RESTARTED`. Audit ghi một lần bắt đầu bởi operator và một lần kết thúc bởi gateway. [Kiểm crash và retry](../../tests/test_session_cli.py) |
| Tạo đồng thời và điều kiện nguồn | PASS | Cùng khóa nhận cùng phiên. Hai khóa tranh một camera cho một 201 và một 409. File thiếu và file hỏng trả lỗi có kiểu. Có thể dùng lại khóa sau khi sửa nguồn. Kiểm nguồn và probe cùng camera chỉ mở một reader. [HTTP](../../tests/test_http.py) · [Reader](../../tests/test_jobs.py) |
| Tính nguyên tử và lỗi lưu trữ | PASS | Ép lỗi khi insert audit làm rollback cả thay đổi trạng thái. Khi SQLite ghi được trở lại, bộ định giờ ghi kết thúc với deadline gốc. [Kiểm SQLite](../../tests/test_sessions.py) |
| Phần cứng, nhận diện và điện thoại | NOT_RUN | Phép kiểm dùng phiên quan sát tổng hợp. HIL của camera thật, inference, tác động và điện thoại thuộc các vòng nghiệm thu riêng. |

**Kết quả chạy.** 25/25 test đạt trong 83,281 giây khi bật MediaMTX, gồm RTSP loopback UDP/TCP và ca STOP/hết hạn trong lúc decoder tổng hợp đang chờ. `pip check` đạt. Bộ kiểm đặc tả xác nhận hai hợp đồng OpenAPI, schema commissioning, fixture, liên kết và 41 cặp SRS/AC. Mã Git của nội dung module phiên là `6fdeaea5`.

Chạy lại bằng lệnh unittest trong [README](../../README.md), bật MediaMTX để chạy cả hồi quy RTSP loopback. Hai chế độ `SCHEDULED` và `ALWAYS` thuộc M3. [Ma trận AC-07](../spec/VERIFICATION.md)
