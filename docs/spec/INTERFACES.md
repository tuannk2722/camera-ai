# Hợp đồng thành phần, giao diện và dữ liệu

Phạm vi là giao diện của project mới. M0 có hợp đồng HTTP đọc được bằng máy. Các bề mặt M1–M4 dưới đây quy định use case, ràng buộc, trường bắt buộc về mặt nghiệp vụ và kết quả lỗi. Khi phát triển từng lát cắt, bổ sung operation tương ứng vào OpenAPI có version trước khi nối PWA. API riêng của app Yoosee và giao thức thiết bị của dự án tham khảo không phải phụ thuộc chạy.

## 1. Ranh giới triển khai

```mermaid
flowchart TD
  CAM["Camera hoặc kênh đầu ghi"]
  PHONE["Điện thoại chủ nhà"]
  CLOUD["Endpoint AI cloud của nhà"]
  subgraph SITE["Trong mạng gia đình"]
    SOURCE["Đầu đọc và phân phối frame"]
    WEB["Gateway API và preview"]
    WORK["Scheduler và engine local"]
    RULE["Gallery, matching và quyết định theo lượt"]
    DB["SQLite, media và outbox"]
    FX["Worker thông báo và adapter điều khiển"]
  end
  CAM --> SOURCE
  SOURCE --> WEB
  SOURCE --> WORK
  WORK --> RULE
  WORK -.->|Ảnh đã cho phép| CLOUD
  CLOUD -.->|Kết quả theo request| WORK
  PHONE <-->|PWA qua HTTPS| WEB
  WEB -->|Phiên và cấu hình có quyền| RULE
  RULE --> DB
  DB --> FX
  FX -->|Kênh đã chọn| PHONE
  FX -->|Lệnh đã kiểm tại chỗ| CAM
```

Đường nét đứt chỉ hoạt động trong phiên cloud đủ điều kiện. Gateway quyết định gửi tin hoặc kích lệnh từ kết quả đã được kiểm tra tại nhà.

| Thành phần | Sở hữu | Hợp đồng với thành phần kế tiếp |
|---|---|---|
| Site service | Auth, vai trò, lịch, phiên, config revision, quyền duyệt | Một quyết định được xác thực, có dấu thời gian và actor; backend kiểm quyền ở mỗi thao tác. |
| Source adapter | RTSP/NVR hoặc replay; health, timeout, ngừng, reconnect | `Frame` bất biến, key nguồn và thống kê thu nhận. ONVIF tùy chọn trả URI/capability rồi chuyển về cùng đường đọc. |
| Video hub | Một upstream cho mỗi stream đã chọn, cấp frame cho preview/AI/recorder | Reader chậm có queue hữu hạn riêng. Thêm người xem không mở thêm camera. Frame cho AI là ảnh nguồn. Preview JPEG ban đầu; WebRTC/HLS có thể thêm qua adapter khi đã đo codec/trễ. |
| Scheduler và engine | Chọn frame/track, transform tọa độ, suy luận local hoặc cloud | `ObservationBatch` cùng bằng chứng chất lượng. Model thread/process có vòng đời rõ, một camera lỗi không làm sai track camera khác. |
| Gallery + matcher | Mẫu theo model-space và revision của nhà | Kết quả KNOWN/UNREGISTERED/UNRESOLVED và reason cho từng mặt trên frame. KNOWN gắn ID người quen với bbox mặt ngay khi commit hợp lệ. Cloud không sở hữu gallery hoặc quyền bật còi. |
| Policy | Tổng hợp các quan sát thành lượt, quyết định thông báo/còi | `VisitDecision` thuần, xác định lại được từ cùng đầu vào, không I/O mạng/DB. |
| Storage + delivery/control | Commit, outbox, quota, worker gửi và điều khiển | Bản ghi có khóa chống trùng, TTL, trạng thái provider/thiết bị và khả năng hủy. STOP vật lý ưu tiên theo [nghiệp vụ](DOMAIN.md). |
| PWA và công cụ lắp | Hiển thị, thao tác theo quyền, chẩn đoán, phê duyệt | Dùng dịch vụ ứng dụng chung; UI không tự kết luận danh tính, truy cập RTSP bằng mật khẩu camera hoặc đẩy lệnh còi từ cache. |

## 2. Hợp đồng nội bộ có kiểu

Các tên trường dưới đây là tên chuẩn để agent nối module. Số đo thời gian có hậu tố đơn vị. `*_id` là định danh bất biến, không tái sử dụng. Đồng hồ UTC theo RFC 3339; các thời điểm monotonic chỉ so trong cùng boot/epoch. Giá trị chưa đo là null kèm lý do, không dùng 0 thay cho thiếu dữ liệu.

| Bản tin | Trường và bất biến |
|---|---|
| Frame | `site_id, camera_id, stream_epoch, sequence, received_mono_ms, received_at, width, height, image_handle`; `source_pts` và timebase nếu có. Sequence tăng nghiêm ngặt trong epoch. Byte thực hoặc buffer RAM có vòng đời tới khi consumer xong; không trả lại buffer còn đang được đọc. Giới hạn kích thước giải mã theo nguồn đã khai báo. |
| InferenceRequest | `request_id, frame_key, session_id, config_rev, gallery_rev, policy_rev, model_space, purpose, compute_mode, max_age_ms`. Khi gửi cloud chỉ truyền phần tối thiểu: opaque request/frame token, model-space/version cần, purpose, ảnh đã mask, kích thước ảnh gốc và crop transform. Revision người dùng được đối soát tại gateway bằng bản đồ request. |
| ObservationBatch | `request_id, frame_key, engine_version, model_space, observations[], timings_ms`. Mỗi observation có bbox nguồn chuẩn hóa, loại body/face, landmark khi có, quality, `reason`, embedding hữu hạn đúng chiều khi đủ điều kiện. Track/ghép người thuộc nhà; các kết quả cloud không được tự gán quyền hành động. |
| VisitDecision | `visit_id, site_id, camera_id, stream_epoch, session_id, track_id, at, identity, person_id?, context, zone_id, reason_codes[], config_rev, gallery_rev, model_space, policy_rev, intended_actions[]`. Chỉ KNOWN cho phép có person_id. Ghi evidence frame keys, phiếu/span, score top-1/margin nếu có quyền; không lưu vector query vào event. |
| Event + delivery intent | `event_id, visit_id, kind, observed_at, recorded_at, revision, mode, media_id?, effects[]`. Key của một thông báo vận hành là `event_id + channel + recipient_id + notification_kind`. Sửa bối cảnh cập nhật lịch sử/các intent còn hủy được. Có cờ test cô lập khỏi history/counter thật. |
| ControlCommand | `command_id, site_id, camera_id, visit_id?, session_id?, action, duration_ms?, issued_at, expires_at, actor, capability_revision, origin`. Gắn đích, command ID và lý do STOP vào request hủy. Trạng thái `PENDING, DISPATCHED, ACKED, OBSERVED, CANCELLED, EXPIRED, FAILED, UNKNOWN_OUTCOME`; ACK/OBSERVED chỉ ghi khi thật sự có nguồn chứng minh. |

**Tọa độ.** Contract miền dùng `[x,y,w,h]` chuẩn hóa trên ảnh nguồn **sau** khi áp orientation đã khai báo, gốc trên trái, giá trị hữu hạn, `w,h>0`, `x+w,y+h <= 1` sau clamp. Cắt ảnh, letterbox và resize phải lưu phép biến đổi ngược; điểm mốc dùng cùng hệ tọa độ hoặc khai báo rõ đơn vị tại adapter. Gắn revision vùng/flip/crop để phát hiện cấu hình lạc hậu. Mask vùng riêng tư trước lưu/phát ngoài theo cấu hình; preview đã mask là mặc định cho thành viên. Không crop lại từ preview.

## 3. HTTP và ranh giới tin cậy

**CLI quản trị phiên thử M1.** Trên listener loopback, operator tạo, đọc và dừng phiên có thời hạn cho camera tổng hợp qua [OpenAPI phiên cục bộ](openapi.admin-sessions.yaml). Gateway giữ deadline, khóa retry và audit trong `sessions.sqlite3` schema v1. Phạm vi dữ liệu và quy tắc khởi động lại nằm trong [thiết kế đã duyệt](../superpowers/specs/2026-12-04-m1-local-timed-sessions-design.md).

**M0.** [openapi.m0.yaml](openapi.m0.yaml) khóa bốn operation: liveness, tạo probe, xem tiến độ/kết quả và hủy probe. Có thể thực thi cùng use case từ CLI. M0 chạy loopback, dùng token vận hành scoped do local operator cung cấp ngoài mã nguồn; liveness công khai chỉ báo tiến trình đang trả lời. `secret://` trỏ tới URI đã được người lắp khai báo trong kho của máy; `fixture://` trỏ tới file hợp lệ trong danh mục replay cục bộ. Không chấp nhận URL tùy ý từ client cloud hoặc đường dẫn tuyệt đối trong payload công khai. Provider không hoạt động trả lỗi có kiểu, không nhúng URL/credential.

**Semantics probe.** `202` trả job ID và Location. Key lặp trong cùng site + scope + operation + payload trong 24 giờ trả về cùng job, key cũ với payload khác trả `409 IDEMPOTENCY_CONFLICT`. Có thể poll hoặc cancel đến khi terminal. Hủy job đã terminal giữ nguyên kết quả. Thu thập chỉ thành công khi có frame hợp lệ trong thời gian đo; replay kết thúc sớm sau khi có frame trả success với lý do hoàn tất EOF. Một probe thành công xác nhận đọc được nguồn, không xác nhận danh tính/còi. Worker restart kết thúc probe chưa hoàn tất với `PROBE_INTERRUPTED`; giữ kết quả/khóa ít nhất trong thời hạn retry. Nguồn hợp lệ nhưng không mở/đọc được sau khi nhận job trả terminal FAILED có reason; lỗi yêu cầu ở HTTP được xử lý trước khi mở camera.

**M1 trở đi.** Backend/PWA cùng origin HTTPS dùng session cookie HttpOnly, Secure và bảo vệ CSRF cho mọi mutation qua cookie. Không đưa token M0 vào local storage hay trang web; tách bề mặt admin loopback khỏi listener PWA. Lấy `site_id` và quyền từ credential server-side. Truy cập ngoài phạm vi phải trả lỗi thống nhất, không tiết lộ tài nguyên nhà khác. Cho phép đăng nhập/quản trị ban đầu qua mã ghép cặp dùng một lần, có hạn, chỉ hiển thị cho người trực tiếp cài tại nhà. Hết phiên/thu hồi quyền phải ngừng cả kênh live đang mở.

| Use case và nghiệp vụ bắt buộc khi bổ sung API v1 | Dữ liệu, kết quả và kiểm lỗi |
|---|---|
| Thêm/sửa camera và capability | Tạo ID ổn định, trả profile đã che credential. Nhận `source_ref`, orientation, vùng, profile; trả revision. Probe chưa thử điều khiển chỉ cập nhật khả năng đọc. Lệnh duyệt capability yêu cầu biên bản và quyền riêng. |
| Bật phiên, STOP, xem live | Start nhận camera, purpose, compute mode, thời lượng/intent và bản cấu hình. Trả session ID, effective mode/deadline, reason nếu bị chặn. STOP có đích, idempotent, ưu tiên và không chờ upload. Preview cấp theo quyền, trả trạng thái stale/nguồn offline; hạn viewer tách khỏi monitoring. |
| Người quen và enrollment | Tạo staging, lấy tiến độ, chấp nhận/hủy, sửa tên, thêm mẫu, xóa. Trả accepted/rejected theo reason và gallery revision sau commit. Staging hết hạn trả `410`; xung đột revision không được ghi đè. |
| Config, commissioning và recommendation | Đọc effective profile đã che, tạo run, lấy report, duyệt phạm vi, apply/rollback theo revision. Cặp `base_revision + report_id` đóng vai trò tiền điều kiện. Scope đã đổi thì yêu cầu đo lại phần liên quan. |
| Events, media, kênh và quyền | Timeline phân trang bằng cursor ổn định `(recorded_at,event_id)`, lọc camera/thời gian/loại. Deep link vào ID phải xác thực lại quyền. Ghép thiết bị push hoặc chat đích qua mã liên kết một lần, có hạn và xác nhận đích; rút đăng ký, test gửi có nhãn. Media hết retention trả `410` cho người có quyền biết tham chiếu, dùng `404` ngoài phạm vi. |
| Lamp/siren/STOP khi có module | Trả `command_id` và trạng thái, không hứa hành động vật lý đã xảy ra lúc nhận HTTP. Trả `409 CAPABILITY_UNVERIFIED` nếu chưa kiểm. Mỗi nhịp ON cần idempotency key. Định danh riêng cho STOP/test; rút quyền ngăn dispatch mới. |
| Backup/restore/update | Các thao tác mất thời gian trả job có actor, trạng thái, stage, dry-run/preflight và kết quả. Restore yêu cầu owner, maintenance và xác nhận bản sao cụ thể. Status ở PWA cho biết có cần đăng nhập, ghép lại provider/camera hoặc kiểm profile. |

**Quy ước lỗi/bản ghi.** Body lỗi HTTP dùng `application/problem+json`, `type, title, status, code, request_id`, `detail` tùy chọn đã che. Xung đột idempotency/state trả 409; `If-Match` sai trả 412 ở endpoint yêu cầu version; khi bắt buộc mà thiếu trả 428. Payload không hợp lệ trả 422, 401/403 theo quyền, 429 có Retry-After khi biết, 503 khi dịch vụ tạm ngừng và chưa tạo job. API web trả danh sách trường cấu hình cho phép chỉnh, áp dụng atomically khi tất cả hợp lệ. Số hay ngày hết hạn từ client không được kéo dài thời hạn server. [OpenAPI 3.1.1](https://spec.openapis.org/oas/v3.1.1.html) · [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457)

### 3.1. Tài nguyên để nối PWA và backend từ M1

Các đường dẫn trong bảng dùng tiền tố `/api/v1`. Đây là thiết kế giao diện cho các lát cắt kế tiếp. Khi thực hiện, agent phải bổ sung request/response, security, mã lỗi và ví dụ vào OpenAPI ở **cùng thay đổi** với endpoint. Chưa công bố hợp đồng cho client bên thứ ba. Với mọi mutation qua cookie, cần CSRF; tạo tài nguyên, gửi test, duyệt áp dụng và tạo lệnh phải kiểm retry. Lệnh STOP và hủy staging là idempotent theo tài nguyên đích.

| Thao tác chính | Quyền tối thiểu | Dữ liệu phải trả về hoặc hệ quả |
|---|---|---|
| `GET /cameras`, `GET /cameras/{camera_id}/status`, `GET /cameras/{camera_id}/preview` | Xem camera đó | Status gồm source state, tuổi frame, session/purpose/compute, deadline, capability và reason. Preview có content type rõ, xác thực và `Cache-Control: no-store`. |
| `POST /cameras`, `PATCH /cameras/{camera_id}` | Quản camera | Tạo trả 201 và stable ID. Sửa kiểm If-Match, chỉ trả cấu hình đã che và revision mới. Credential được ghi qua cơ chế nhập secret có quyền, phản hồi không echo giá trị. |
| `POST /cameras/{camera_id}/sessions`, `POST /sessions/{session_id}/stop` | Vận hành camera | Start nhận purpose/intent/deadline hoặc duration và trả 201. Stop trả 200 trạng thái đã dừng sau khi fence session. Lặp STOP cũ không dừng session mới. |
| `POST /enrollments`, `GET /enrollments/{id}`, `POST /enrollments/{id}/commit`, `DELETE /enrollments/{id}` | Quản gallery | Tạo trả staging ID và hạn. GET trả tiến độ/reason. Commit trả person ID và gallery revision. DELETE hủy staging chưa commit. |
| `GET /people`, `PATCH /people/{id}`, `DELETE /people/{id}` | Quản gallery | Danh sách metadata và trạng thái mẫu theo model-space. Sửa tên/xóa cần revision. Thêm mẫu cho người cũ qua enrollment có target ID. |
| `GET /events`, `GET /events/{id}`, `GET /media/{id}` | Xem lịch sử/media trong phạm vi | Danh sách có next cursor, chi tiết chứa visit, reason, route/receipt và media reference có hạn. Kiểm quyền lại khi tải file. |
| `POST /notification-targets`, `POST /notification-targets/{id}/test`, `DELETE /notification-targets/{id}` | Quản kênh hoặc ghép thiết bị của chính mình theo chính sách | Trả target ID và trạng thái ghép; test có audit và nhãn TEST, trả delivery ID, không kích còi. |
| `POST /commissioning-runs`, `GET /commissioning-runs/{id}`, `POST /recommendations/{report_id}/apply` | Lắp/đo, người duyệt là owner hoặc được ủy quyền rõ | Run trả 202/job. Apply nhận candidate ID và scope đã duyệt, yêu cầu If-Match effective config. Khi report không đủ bằng chứng chỉ cho áp cấu hình quan sát. |
| `POST /cameras/{camera_id}/commands`, `GET /commands/{command_id}` | Điều khiển capability cụ thể | Tạo trả 202 và command ID. Từ chối capability chưa verified cho lệnh vận hành; đường test commissioning dùng quyền/thủ tục riêng. |

Ví dụ sự kiện thử cho PWA: một lượt có `identity=UNREGISTERED`, `person_id=null`, `context=ACCOMPANIED`, `mode=MONITOR` và reason `KNOWN_COMPANION`. Với site chọn tin nhẹ, tập tác động là một notification loại `INFO` tới mỗi đích đã bật và đủ điều kiện, không có `siren_pulse`. Thay lựa chọn bằng `history_only` cho cùng lượt thì chỉ lưu lịch sử. Test phải kiểm cả bảng command/outbox thật, ngoài việc kiểm nhãn hiển thị.

## 4. Sở hữu dữ liệu và nhất quán

| Nhóm entity | Khóa/ràng buộc cần giữ qua phiên bản |
|---|---|
| Site, actor, role, credential_ref, camera, stream profile, capability | Camera tách model vật lý và kênh NVR. Năng lực theo firmware + adapter + loại lệnh, có nguồn bằng chứng và ngày. Credential riêng cho thiết bị/kênh ngoài; lưu reference và che UI. |
| Effective config, recommendation, calibration, support envelope | Revision bất biến và cấu hình tốt gần nhất; dữ liệu hiệu chỉnh ràng buộc vị trí, vùng, solver, model, gallery và phạm vi ngày/đêm/tải. Phân biệt report sinh tự động và approval có actor/timestamp. |
| Person, enrollment session, sample | Person ID theo site; mẫu có model-space, purpose, nguồn, thời điểm và cờ active. Ghi/tăng gallery revision cùng transaction. Có trạng thái staging/committed/expired/revoked và quy trình dọn. |
| Session, visit, event, media | Unique khóa lượt, media có checksum/size/retention. Tên người ở UI có thể đổi; bảo toàn audit cần thiết theo yêu cầu xóa. Mốc thời gian đo và lưu là các trường riêng. |
| Outbox, recipient/subscription, delivery, command receipt, audit | Unique khóa tác động, lease có hết hạn, trạng thái gửi và attempt. Audit có actor, site, action, revision, kết quả; lược payload nhạy cảm. |

SQLite local trên đĩa máy nhà, dùng migration có version. Ghi event và intent trong cùng giao dịch; sau commit worker mới phát tác động ON hoặc tin. Media có thể dùng file tạm trên cùng volume, đổi tên nguyên tử, ghi metadata trong transaction và đối soát khi khởi động. Nếu ảnh mất/không lưu được nhưng DB còn tốt và nhà cho gửi tin chữ, ghi event và lý do `MEDIA_UNAVAILABLE` rồi xử lý theo lựa chọn kênh. DB không commit được thì không phát ON/tin vận hành mới. Viết STOP có đường ưu tiên riêng.

Worker nhận lease có hạn, kiểm lại quyền/TTL/cancellation ở ranh giới dispatch. Delivery có thể `PENDING, IN_FLIGHT, ACCEPTED, RETRY_WAIT, UNKNOWN_OUTCOME, EXPIRED, CANCELLED, FAILED`. `ACCEPTED` mới là provider nhận. Crash sau khi provider nhận nhưng trước khi commit ACK là tình huống mơ hồ: với provider không có idempotency hoặc tra cứu xác nhận, đánh dấu UNKNOWN_OUTCOME thay vì tự gửi lại một cách mù quáng. `429` hoặc từ chối tạm thời đã biết chưa gửi có thể retry trong TTL; lỗi credential/thu hồi đích dừng worker của đích đó. Hủy pending không hồi tố tác động đã phát. Khi nhiều lượt cùng dùng một còi, chỉ STOP theo lệnh đang sở hữu actuator; dồn/đè nhịp có thể phá giới hạn thời gian nên không kéo dài nhịp từ lượt khác.

## 5. Cloud port và bảo vệ hạn mức

Gateway chủ động gọi endpoint HTTPS có xác thực, credential riêng cho site. `CROP_CLOUD` gửi crop đã mask + transform; `FRAME_CLOUD` gửi một frame giảm nhịp có kích thước/codec được phép. Cloud trả danh sách observation, model-space và ID khớp request. Kiểm hình học/chiều vector/số lượng/byte, giới hạn đồng thời, deadline trên đồng hồ gateway và revision ngay trước dùng. Timeout không tạo phiếu; không nhận response ngoài request đang chờ. Endpoint phải loại bỏ ảnh khỏi bộ nhớ tạm sau yêu cầu theo cấu hình và tắt log body. Không gửi gallery, nhãn tên người, secret camera, lịch sử hoặc lệnh điều khiển trong request AI.

Trước khi tạo request, gateway phải có scope dữ liệu chủ nhà cho phép, trial đủ điều kiện và quota còn lại theo phút/request/byte của phiên. Giữ chỗ quota atomically trước dispatch, kể cả retry; đối soát sau khi biết kích thước, không hoàn lại phần có thể đã tính phí. Dịch vụ miễn phí theo chương trình của nhà cung cấp phải có cơ chế tự dừng và bằng chứng kiểm tài khoản; các bộ đếm app chỉ thu hẹp việc dùng credit. Hết hạn/hết quyền/không xác minh được thì dừng gửi, bỏ request quá hạn, hiển thị reason. Chỉ fallback local nếu chủ nhà chọn, cấu hình local đã đo và tương thích model/gallery; giữ thời hạn phiên. Tắt cloud vẫn cho phép xem video LAN và sự kiện đã ghi khi gateway còn hoạt động.
