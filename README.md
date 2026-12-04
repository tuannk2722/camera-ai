# Camera AI cho hộ gia đình

Gateway local đọc được replay và RTSP thủ công. Từ PowerShell, người vận hành tạo probe qua CLI, theo dõi hoặc hủy qua HTTP, rồi đọc thống kê giải mã. CLI cũng hỗ trợ phiên quan sát tổng hợp có thời hạn của M1. Fixture trong repo có 24 frame 64 × 48, mã hóa FFV1 trong Matroska ở 12 frame/s.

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

### Thử phiên quan sát có thời hạn

Giữ gateway đang chạy và dùng cửa sổ operator đã đặt token như hướng dẫn trên. Đoạn sau tạo phiên 30 giây cho camera tổng hợp `example-entry`, xem trạng thái và dừng theo ID.

```powershell
$sessionKey = [guid]::NewGuid().ToString()
$session = .\.venv\Scripts\python.exe -m camera_ai session-start --duration-s 30 --key $sessionKey | ConvertFrom-Json
.\.venv\Scripts\python.exe -m camera_ai session-status $session.id
.\.venv\Scripts\python.exe -m camera_ai session-stop $session.id
```

Gateway xác nhận đọc được một frame, trả `ACTIVE` và giữ thời hạn kể cả khi đóng cửa sổ operator. Để thử hết giờ, tạo phiên mới và đọc trạng thái sau deadline. Kết quả là `STOPPED / DURATION_REACHED`. Dừng sớm trả `OPERATOR_STOPPED`. Sau khi gateway khởi động lại với cùng thư mục trạng thái, phiên bị gián đoạn trả `GATEWAY_RESTARTED`. Dùng lại khóa và thời lượng để lấy đúng phiên. Một khóa mới trong khi phiên đang chạy trả `409 RESOURCE_BUSY`.

Thời lượng thử là 1–1800 giây. Phiên chạy với `OBSERVE / LOCAL / TIMED`. Trạng thái `ACTIVE` cho biết phiên còn hiệu lực. Kiểm nguồn chỉ đọc tới frame đầu. Nhật ký và khóa retry nằm trong `sessions.sqlite3` dưới `--state-dir`. [Hợp đồng quản trị loopback](docs/spec/openapi.admin-sessions.yaml)

### Kiểm kết quả worker đến muộn (M1, SES-02 / AC-08)

Chạy `.\.venv\Scripts\python.exe -m camera_ai replay-result-check` từ gốc repo. Lệnh mở fixture tổng hợp, tạo phiên và SQLite tạm riêng, rồi in JSON theo từng ca. Có thể chạy khi gateway của nhà đang tắt. Worker tính tổng giá trị pixel và chờ cho tới khi ca thử cho phép trả kết quả.

Ngày 04/12/2026, trên Windows x64 với CPython 3.14.2, lệnh công bố kết quả cho 2/16 ca (frame hợp lệ và frame đầu của epoch mới). 14 ca còn lại công bố 0 kết quả. Các ca này gồm STOP, hết hạn phiên hoặc frame, đổi phạm vi, khôi phục revision cũ, frame trùng hoặc đảo thứ tự, và phản hồi sai request ID, frame hoặc model-space. Gateway giữ khóa frame và deadline từ lúc giao việc. Kết quả thử chỉ tồn tại trong RAM. Gallery và model dùng revision tổng hợp. Phiếu nhận diện, HIL và đường phát tác động thật là `NOT_RUN`. [Phép kiểm CLI](tests/test_replay_result.py)

### Kiểm tọa độ sau crop và letterbox (M1, VIS-01 / AC-09)

Chạy `.\.venv\Scripts\python.exe -m camera_ai replay-geometry-check` tại gốc repo. CLI đọc frame đầu của fixture 64 × 48 và dùng ba khung đầu vào tổng hợp. Phép thử mô tả một crop `[8, 6, 40, 24]` trên ảnh nguồn, resize thành 60 × 36 và thêm 12 pixel đệm ở trên và dưới. CLI in khung `[x, y, w, h]` chuẩn hóa theo ảnh nguồn và trả mã thoát 0 khi cả ba ca khớp kết quả mong đợi.

Ngày 04/12/2026, trên Windows x64 với CPython 3.14.2, khung trong ảnh quy về `[14, 12, 14, 8]` pixel. Khung cắt qua đệm quy về `[18, 6, 10, 4]` pixel sau khi bỏ phần đệm. Cả hai khớp tọa độ chuẩn trong giới hạn 1 pixel. Khung nằm trọn trong đệm trả `null`. Ghép mặt với track, cấp lượt cho track và HIL là `NOT_RUN` trong vòng này. [Phép kiểm replay và đệm ngang](tests/test_replay_geometry.py)

### Kiểm nhận diện từng mặt (M1, VIS-01/VIS-02 · một phần AC-09/10)

Chạy `.\.venv\Scripts\python.exe -m camera_ai replay-face-check` để xem kết quả ngay trên frame đầu của từng cảnh replay. Các khung mặt, vector và tên người đều là dữ liệu tổng hợp. CLI dùng phiên OBSERVE và SQLite tạm. Mã thoát 0 khi cả năm cảnh đạt.

Trong cảnh chỉ thấy mặt, kết quả trả tên An cùng tọa độ mặt và `track_id: null`. Khi hai thân người chồng nhau, mặt của An vẫn nhận đúng tên ở cả hai thứ tự phát hiện. Mặt còn lại đồng điểm giữa hai danh tính nên trả `UNRESOLVED`. Cảnh ghép duy nhất trả thêm ID track. Ca STOP trước commit trả danh sách rỗng. Tên trên khung mặt chỉ là kết quả cho frame hiện tại. Quyết định khách đi cùng cần bằng chứng riêng cho lượt và vùng.

Bộ so khớp dùng ngưỡng fixture trong DOMAIN và lấy điểm cao nhất trong các mẫu của từng người. Phép thử dùng vector đã trích xuất sẵn. Độ chính xác trên ảnh camera, hiển thị PWA, bỏ phiếu theo lượt và đường tác động thật là `NOT_RUN`. [Ca kiểm nhận diện](tests/test_face_recognition.py)

### Cấp nguồn RTSP trên Windows

Chạy bằng tài khoản Windows sẽ mở gateway. Chọn một tên cho mỗi nguồn và nhập URL RTSP vào prompt ẩn. Công cụ tạo file JSON mới trên ổ cục bộ, ngoài repo, với ACL riêng cho tài khoản hiện tại. URL có thể gồm credential đã được chủ nhà cấp. Để thay danh mục, tạo file mới và khởi động lại gateway với đường dẫn mới.

```powershell
$sources = Join-Path $env:LOCALAPPDATA 'CameraAI/private/sources.json'
.\.venv\Scripts\python.exe -m camera_ai.source_setup $sources entry
.\.venv\Scripts\python.exe -m camera_ai serve --secrets-file $sources
```

Đặt token operator cho hai cửa sổ như hướng dẫn ở trên. Ở cửa sổ operator, chọn transport tường minh theo nguồn. CLI gửi cùng hợp đồng POST như replay.

```powershell
.\.venv\Scripts\python.exe -m camera_ai probe --camera-key entry --source-ref secret://entry --transport udp --duration-s 30
```

Gateway kiểm owner và quyền file trước khi đọc. Nếu chưa cấu hình provider, API trả 503 trước khi nhận job. Nếu đã cấp job và alias thiếu, file sai quyền hoặc URI không hợp lệ, kết quả là `FAILED / SOURCE_UNAVAILABLE`. Cùng camera, alias và transport chia sẻ một bộ đọc. Đổi transport trong lúc bộ đọc đó đang hoạt động trả 409. Mỗi kết nối có hạn mở 4 giây và hạn chờ frame 3 giây. Khi gặp lỗi kết nối tạm thời, gateway mở lại tối đa hai lần trong thời lượng job, với backoff và jitter. Sau khi kết nối lại hoặc đổi kích thước ảnh, frame bắt đầu epoch mới. M0 dùng frame gray8 cho probe với giới hạn 4096 × 2160.

### Kiểm RTSP bằng nguồn tổng hợp

Phép kiểm tích hợp tùy chọn dùng FFmpeg có encoder libx264 trên PATH và MediaMTX. Máy dev dùng FFmpeg 9.0.2 và MediaMTX 1.22.0 Windows amd64. SHA-256 của zip MediaMTX là `31442c7b06f99a5c1804b3f06d1627583981b0489ed752bc29935635c80ed479`. Test tự mở các tiến trình trên loopback, dùng UDP 29240–29241 và cổng TCP tạm rồi dừng chúng. [MediaMTX 1.22.0](https://github.com/bluenviron/mediamtx/releases/tag/v1.22.0)

```powershell
$env:CAMERA_AI_TEST_MEDIAMTX = Join-Path $env:LOCALAPPDATA 'CameraAI/dev-tools/mediamtx/1.22.0/mediamtx.exe'
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Làm việc với Codex

Repo dùng plugin Superpowers cho vòng thiết kế và kiểm chứng. Trên Windows, cài cho tài khoản Codex bằng `codex.cmd plugin add superpowers@openai-curated --json`, rồi mở phiên Codex ở gốc repo. Đối chiếu trường `version` trong kết quả cài với revision marketplace đã kiểm `981b02c0` (manifest Superpowers `6.3.0`). Lệnh cài từ marketplace có thể trả bản mới hơn; khi nâng cấp, đọc lại skill và script thay đổi trước khi dùng. [Nguồn gói đã kiểm](https://github.com/openai/plugins/tree/981b02c0c44058b595f3b4180002c3ae3c806d40/plugins/superpowers)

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

**Đã chốt vòng đo nguồn M0.** Khi bàn giao, ghi riêng theo model, firmware và điều kiện mạng ba khả năng: đọc được hình, xem đồng thời bằng app hãng và tự phục hồi sau gián đoạn. Trên Uho-S2E đã thử, gateway đọc được luồng chính 1080p qua UDP và TCP. App hãng mất kết nối khi máy tính đang đọc luồng và xem lại được sau khi dừng luồng đó. Phục hồi trên camera thật còn ở trạng thái `NOT_RUN`; phần này được đối chiếu lại khi nghiệm thu thiết bị. [Biên bản Uho-S2E](docs/verification/m0-uho-s2e.md) · [Bằng chứng reconnect tổng hợp](docs/verification/m0-rtsp.md)

**M1 · SES-01 / AC-07.** CLI cục bộ đã có vòng đời phiên quan sát có thời hạn trên fixture tổng hợp. Phạm vi và kết quả kiểm STOP, deadline và khởi động lại nằm trong [biên bản M1](docs/verification/m1-local-timed-sessions.md). [Lộ trình và tiêu chí nghiệm thu](docs/spec/VERIFICATION.md)
