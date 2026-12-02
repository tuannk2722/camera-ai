# Biên bản M0 · Replay tổng hợp qua CLI và HTTP

Ngày 02/12/2026, Codex chạy commit `5121819` từ bản clone mới trên Windows 11 x64 build 26300. Venv mới dùng CPython 3.14.2, FastAPI 0.165.0 và PyAV 19.0.2, cài từ [lockfile](../../requirements-dev.lock). Site dùng fixture `entry-synthetic`, không có model AI hoặc thiết bị thật trong phép thử.

| Phép kiểm | Trạng thái | Quan sát |
|---|---|---|
| SYS-02 / AC-02, phần checkout và replay | PASS | Clone ở thư mục tạm trên ổ C, cài wheel vào venv mới, `pip check` thành công. Chạy được gateway và CLI từ bản clone. |
| CAM-01 / AC-03, phần replay | PASS | 24 frame hợp lệ, 64 × 48, 0 frame lỗi. Có 24 dòng trace. Token operator vắng mặt trong log gateway. Test kiểm sequence, epoch và PTS. Sinh lại fixture từ script cho cùng SHA-256. |
| CAM-02 / AC-04, hai probe trên một nguồn replay | PASS | Hai job dùng một lần mở decoder. Hủy một job, job còn lại tiếp tục đến deadline. |
| API-01 / AC-41, các operation M0 với replay | PASS | Chạy qua socket loopback và CLI. Kiểm validation, body lỗi, retry đồng thời, xung đột, hủy lặp và kết quả terminal. Job dở dang được đối soát khi tiến trình mở lại SQLite. |
| Bộ kiểm repo | PASS | 9 test đạt. Validator OpenAPI 3.1 và JSON Schema Draft 2020-12, format, fixture âm/dương, liên kết file Markdown và 41 cặp ID SRS/AC đạt. |
| RTSP, HIL tại nhà, preview/AI chung nguồn | NOT_RUN | Lát cắt dùng nguồn tổng hợp. Chưa có số đo thực địa. |
| Chạy trên GitHub-hosted runner | NOT_RUN | Workflow đã có trong repo cục bộ. Chủ dự án sẽ chọn remote sau. |

Gateway chạy bằng `python -m camera_ai serve --trace-frames` với state tạm. CLI tạo job qua HTTP loopback với `python -m camera_ai probe`. Dưới đây là snapshot trả về trong lần chạy độc lập lúc 16:59 UTC. Thời gian là số đo của lần chạy trên máy phát triển.

```json
{
  "id": "c8866adc-b769-432f-9eca-e177a5c68e38",
  "camera_key": "example-entry",
  "state": "SUCCEEDED",
  "reason": "END_OF_FILE",
  "created_at": "2026-12-02T16:59:20.816016+00:00",
  "stats": {
    "valid_frames": 24,
    "invalid_frames": 0,
    "width": 64,
    "height": 48,
    "elapsed_ms": 1930.2864000001136,
    "first_frame_ms": 36.71570000005886
  }
}
```

Lần chạy cuối diễn ra khi phiên Codex có quyền `danger-full-access`. Git yêu cầu xác nhận quyền sở hữu vì bản clone tạm được tạo ở phiên sandbox trước đó. Phép kiểm liên kết dùng ngoại lệ `safe.directory` đúng đường dẫn clone, chỉ trong tiến trình kiểm. Cách chạy lại các phép kiểm và phạm vi còn lại của M0 nằm trong [hướng dẫn dự án](../../README.md).
