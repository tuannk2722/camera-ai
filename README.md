# Camera AI cho hộ gia đình

Gateway local đang có lát cắt replay đầu tiên của M0. Từ PowerShell, người vận hành tạo một job qua CLI, theo dõi hoặc hủy qua HTTP, rồi đọc thống kê giải mã. Fixture trong repo có 24 frame tổng hợp 64 × 48, mã hóa FFV1 trong Matroska ở 12 frame/s. Lát cắt này chạy offline sau khi cài các dependency.

## Chạy từ checkout mới

Dùng Git và CPython 3.14 x64 trên Windows. Đứng ở thư mục chứa README này. Lệnh dưới đây tạo môi trường riêng và chạy cùng phép kiểm với CI.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements-dev.lock
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe scripts/check_specs.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Bộ test tự mở và đóng một gateway HTTP thật trên cổng loopback tạm, tạo token riêng rồi chạy CLI bằng một tiến trình khác. Đây là cách ngắn nhất để kiểm toàn bộ đường replay ở một máy mới.

### Tự chạy một probe

Mở hai cửa sổ PowerShell ở gốc repo. Trong **cả hai**, nhập cùng một token bí mật do bạn chọn cho lần chạy local. Lệnh này nhận giá trị qua prompt ẩn.

```powershell
$env:CAMERA_AI_OPERATOR_TOKEN = [Net.NetworkCredential]::new('', (Read-Host 'Token M0' -AsSecureString)).Password
```

Ở cửa sổ **gateway**, chạy lệnh dưới đây. Mặc định gateway chỉ nghe `127.0.0.1:8765`, dùng một tiến trình và lưu job trong `.state/probes.sqlite3`. Tùy chọn `--state-dir` đổi thư mục này. Trace ghi epoch, sequence, thời gian và kích thước từng frame.

```powershell
.\.venv\Scripts\python.exe -m camera_ai serve --trace-frames
```

Ở cửa sổ **operator**, tạo job và đọc kết quả cuối. Dùng cùng khóa để lấy lại job đó sau khi mở lại terminal hoặc gateway.

```powershell
.\.venv\Scripts\python.exe -m camera_ai probe --key demo-entry-001
```

Với nguồn mới mở và thời lượng mặc định, kết quả mong đợi là `SUCCEEDED`, `END_OF_FILE`, 24 frame hợp lệ và kích thước 64 × 48. Để thao tác khi job còn chạy, dùng `probe --no-wait`, sau đó `get <id>` hoặc `cancel <id>`. Ctrl+C ở cửa sổ gateway để dừng.

### Gọi HTTP trực tiếp

Cũng từ cửa sổ operator, đoạn sau tạo job bằng khóa mới và đọc snapshot tại đường dẫn trong header `Location`. Đổi phương thức GET thành DELETE để hủy. Hủy sau khi job đã kết thúc sẽ trả lại kết quả cuối.

```powershell
$base = 'http://127.0.0.1:8765'
$headers = @{ Authorization = "Bearer $env:CAMERA_AI_OPERATOR_TOKEN"; 'Idempotency-Key' = [guid]::NewGuid().ToString() }
$body = @{ adapter = 'replay'; camera_key = 'example-entry'; source_ref = 'fixture://entry-synthetic'; duration_s = 10 } | ConvertTo-Json
Invoke-RestMethod "$base/health/live"
$job = Invoke-WebRequest -UseBasicParsing -Method Post -Uri "$base/api/v1/probes" -Headers $headers -ContentType 'application/json' -Body $body
Invoke-RestMethod -Method Get -Uri ($base + $job.Headers['Location']) -Headers $headers
```

API M0 có một site và một quyền operator cục bộ. CLI gửi request đến cùng gateway. Hai job đang đo cùng camera và nguồn dùng chung một bộ đọc, mỗi job đếm frame từ lúc tham gia. Giới hạn cho vòng dev là 16 job đang hoạt động. SQLite giữ khóa retry và kết quả ít nhất 24 giờ. Sau khi tiến trình mất đột ngột, job dở dang kết thúc với `PROBE_INTERRUPTED`.

## Làm việc với Codex

Khởi chạy `codex.cmd` ở gốc repo trên Windows. Repo cung cấp [quy ước cho agent](AGENTS.md) và [cấu hình Codex](.codex/config.toml). Codex đọc hướng dẫn theo cây thư mục khi bắt đầu phiên. Cấu hình project áp dụng cho project đã được đánh dấu tin cậy. Mở `/status` ở đầu phiên để xem cấu hình thực tế. [Hướng dẫn AGENTS.md](https://learn.chatgpt.com/docs/agent-configuration/agents-md) · [Cấu hình project](https://learn.chatgpt.com/docs/config-file/config-basic)

Mặc định đã chọn là Windows sandbox với `workspace-write`, `on-request` và mạng shell tắt. Venv quản lý dependency Python. Sandbox và chính sách máy kiểm soát quyền thực thi. Token camera, video gia đình và dữ liệu vận hành riêng thuộc máy của chủ nhà. [Sandbox và quyền duyệt của Codex](https://learn.chatgpt.com/docs/agent-approvals-security)

Quy trình dùng trực tiếp SRS, hợp đồng và ma trận AC sẵn có. Mỗi vòng chọn một thay đổi nhỏ, chốt tiêu chí với chủ dự án, chạy test qua entry point thật, review diff rồi mới quyết định merge. Khi có remote GitHub, chủ repo có thể đặt job `verify` và review của người làm điều kiện merge vào `main`. [Đặc tả hệ thống](SPEC.md) · [Ma trận nghiệm thu](docs/spec/VERIFICATION.md) · [Workflow Windows](.github/workflows/ci.yml)

## Phạm vi đã kiểm và điểm dừng

Kết quả trên Windows x64, phiên bản đã chạy và snapshot trả về từ CLI nằm trong [biên bản replay M0](docs/verification/m0-replay.md).

| Phạm vi | Bằng chứng có thể chạy lại |
|---|---|
| SYS-02 / AC-02, CAM-01 / AC-03, phần replay | Fixture đi cùng checkout, có kiểm SHA-256 trước khi mở. Decoder trả pixel, kích thước, sequence, timestamp và epoch. Test phân biệt file thiếu và file bị cắt. [Adapter và danh mục nguồn](camera_ai/replay.py) · [Test frame](tests/test_replay.py) |
| CAM-02 / AC-04, hai probe tổng hợp | Đếm số lần mở nguồn khi hai probe cùng chạy, hủy một job và kiểm job còn lại vẫn nhận frame đến deadline riêng. [Test vòng đời job](tests/test_jobs.py) |
| API-01 / AC-41, bốn operation M0 với replay | CLI gọi HTTP thật. Test đối chiếu body với OpenAPI, retry đồng thời, xung đột payload, hủy lặp, lỗi nguồn và khôi phục sau crash. [Hợp đồng M0](docs/spec/openapi.m0.yaml) · [Test HTTP](tests/test_http.py) |
| Tính nhất quán của đặc tả | Validator OpenAPI 3.1, Draft 2020-12 có kiểm format, fixture dương/âm, đường dẫn trong Markdown và đối chiếu ID hai chiều. [Lệnh kiểm](scripts/check_specs.py) |

PyAV cung cấp decoder FFmpeg cho lát cắt này. Script sinh fixture chỉ dùng một dải sáng di chuyển. Model AI chưa tham gia. Các phiên bản Python package dùng cho dev/CI nằm trong [lockfile](requirements-dev.lock). [Script sinh video](scripts/make_fixture.py) · [Thông tin PyAV](https://pypi.org/project/av/)

**Điểm duyệt tiếp theo** là adapter RTSP đọc thủ công, kho `secret://`, timeout và epoch khi reconnect. Bản replay trả `503 SERVICE_UNAVAILABLE` cho yêu cầu RTSP hợp lệ trước khi cấp job. HIL camera, vận chuyển UDP/TCP, preview và AI dùng chung upstream vẫn ở trạng thái `NOT_RUN`. Chủ nhà sẽ chọn camera và cấp quyền đọc cục bộ khi đến vòng này.
