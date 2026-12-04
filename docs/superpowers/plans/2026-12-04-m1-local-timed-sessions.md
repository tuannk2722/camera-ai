# Triển khai phiên quan sát cục bộ M1

Một agent thực hiện theo `executing-plans` trên nhánh tính năng. [Thiết kế đã duyệt](../specs/2026-12-04-m1-local-timed-sessions-design.md) quy định ba lệnh CLI, dữ liệu tổng hợp, thời hạn, quyền operator và tiêu chí nghiệm thu.

## Trình tự và phép kiểm

- [x] **Vòng đời và hồi phục.** Trong `tests/test_sessions.py`, kiểm qua API đang chạy và qua dịch vụ với đồng hồ điều khiển được. Ví dụ, `start(key, 1)` hai lần phải trả cùng ID. Tại đúng deadline, `stop(id)` phải trả `DURATION_REACHED`. Đọc SQLite sau khi restart để đối chiếu audit. Dùng `camera_ai/sessions.py` cho timer, transaction cấp ID/khóa retry và thao tác dừng theo ID.
- [x] **Điều kiện nguồn.** Trong `tests/test_jobs.py`, cấp cùng một iterator cho probe và yêu cầu xác nhận frame. Đếm một lần mở reader, cho decoder chờ rồi kiểm event loop vẫn xử lý việc khác, sau đó cho trả frame hoặc lỗi. Trong `camera_ai/jobs.py`, cho phép chờ frame đầu từ reader hiện tại và giải phóng lượt chờ độc lập với probe.
- [x] **Đường dùng thật.** Mở route quản trị trên gateway trong `camera_ai/api.py` và nối ba subcommand ở `camera_ai/__main__.py`. Kiểm 201, 401, 403, 404, 409, 422 và lỗi nguồn có kiểu. Dùng CLI trong tiến trình khác để start, status và stop. Ngắt gateway khi phiên còn chạy và mở lại cùng state dir. Khai báo ba operation trong `docs/spec/openapi.admin-sessions.yaml` và kiểm bằng `scripts/check_specs.py`.
- [x] **Nghiệm thu.** Ghi cách dùng trong README và kết quả trong `docs/verification/m1-local-timed-sessions.md`. Kiểm diff, `pip check`, `scripts/check_specs.py`, `python -m unittest discover -s tests -v` với MediaMTX/FFmpeg loopback. Ghi riêng phạm vi AC-07 đã chạy và HIL.

Chạy test mục tiêu từ Python của `.venv` trước mỗi thay đổi hành vi, xác nhận lỗi đúng nguyên nhân, rồi chạy lại sau khi sửa. Bộ hồi quy dùng unittest, HTTP loopback, SQLite tạm và fixture trong Git.
