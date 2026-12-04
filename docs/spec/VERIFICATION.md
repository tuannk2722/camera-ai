# Ma trận nghiệm thu và hướng dẫn triển khai cho agent

Mỗi ca dưới đây xác minh một yêu cầu được định danh trong [SRS](../../SPEC.md). Nhiều ca dùng chung fixture nhưng mỗi kết quả phải có bằng chứng riêng. Trạng thái ban đầu của mọi ca sản phẩm là **chưa chạy**. Kiểm cấu trúc spec/JSON/OpenAPI, số đo offline ở bản nháp hay test đạt trong dự án khác đều không phải PASS của sản phẩm này.

**Phương pháp:** T = test tự động, D = demo có người quan sát, A = phân tích số liệu, I = kiểm tra artifact/cấu hình, H = test phần cứng hoặc điện thoại thật. Một fixture tổng hợp có thể xác minh quy tắc “không hú”; năng lực nhận ra đúng người ở nhà và đường tự tắt của còi cần bằng chứng thực riêng.

## 1. Ma trận truy vết yêu cầu ↔ phép kiểm

| Ca | Yêu cầu | Cách kiểm | Điều kiện đạt và bằng chứng cần giữ |
|---|---|---|---|
| AC-01 | SYS-01 | T · Tạo hai cài đặt với ID tài nguyên trùng có chủ ý; thử owner, viewer, người lắp hết hạn, session bị thu hồi. | Đúng site/quyền mới xem live, người, event, media hoặc phát lệnh; đổi ID URL không cấp thêm quyền. Có bảng kết quả theo vai trò. |
| AC-02 | SYS-02 | I/T · Checkout sạch ở đường dẫn khác; vô hiệu quyền đọc hai workspace nghiên cứu. Chạy replay với model có/thiếu. | Pipeline hoặc thông báo thiếu artifact đúng loại; không phụ thuộc ổ D:, cache riêng hoặc venv cũ. Giữ manifest và log đã che. |
| AC-03 | CAM-01 | T/H · Cùng consumer đọc fixture và nguồn thực; khai báo 720p, backend trả frame kích thước khác. | Dùng width/height thực, sequence tăng, monotonic có nghĩa trong epoch. Replay không gửi mạng đến provider/còi. |
| AC-04 | CAM-02 | T/H · Bật probe + preview + AI từ một luồng; chạy hai nguồn giả lập cần transport khác. | Đếm đúng một upstream mỗi stream; UDP/TCP không ghi đè lẫn nhau; viewer chậm không chặn luồng AI. Kiểm app hãng cùng mở trên camera thật khi bàn giao. |
| AC-05 | CAM-03 | T/H · Lỗi đọc/chờ treo/rút mạng/reboot, cho nguồn thứ hai tiếp tục. | Timeout hữu hạn, backoff, trạng thái giảm chất lượng, epoch mới khi có hình; nguồn thứ hai vẫn có frame và track riêng. Ghi thời gian phục hồi thực. |
| AC-06 | CAM-04 | I/H · Thử camera chỉ có RTSP và một họ thiết bị hoặc NVR khác; thử đúng kênh sau reboot. | Đúng model/firmware, kết quả tách chức năng, profile được hãng quảng bá không tự thành verified. Thiếu thiết bị thứ hai ghi chưa đo và chưa công bố đa hãng. |
| AC-07 | SES-01 | T/D · Khởi động lại TIMED, SCHEDULED và ALWAYS, STOP thủ công giữa lịch, hết hạn lúc worker bận. | Đúng bảng phiên; không hồi sinh phiên/lệnh cũ, STOP không chờ upload, deadline không bị kéo dài. Log có actor, reason và session ID. |
| AC-08 | SES-02 | T · Dùng barrier chặn inference, thay config/gallery hoặc STOP, trả frame trễ/đảo thứ tự. | Commit không nhận kết quả cũ, không sinh event hành động sau STOP; epoch mới bắt đầu phiếu từ đầu. |
| AC-09 | VIS-01 | T/D · Dùng crop/letterbox biết tọa độ, hai người bị chồng, một người chỉ thấy mặt, track cuối danh sách lặp nhiều frame. | Box hồi về đúng ảnh nguồn trong sai số pixel do resize đã công bố, trả KNOWN cho mặt đủ điểm ngay cả khi không thấy body hoặc body chồng nhau, không cộng phiếu cho track mơ hồ, track cuối được cấp lượt trước khi lặp lại track đã xét khi cả hai còn eligible. |
| AC-10 | VIS-02 | T · Hai mặt tách được trong một frame (một quen, một chưa rõ), đảo thứ tự detection. Gallery rỗng, 1 và 2 người; top-2 là hai mẫu cùng một người; vector sai chiều/NaN; span 399/400 và 599/600 ms, frame trùng. | Ngay frame đầu, chỉ mặt đủ điểm và margin nhận KNOWN cùng đúng ID và bbox ở cả hai thứ tự. Danh tính của lượt theo vote window trong DOMAIN. Không cộng phiếu cho frame lặp, không khớp chéo model-space; ghi lý do cho vùng điểm mơ hồ. |
| AC-11 | ENR-01 | T/D · Hai lượt đăng ký bằng PWA, xen ảnh mờ/trùng/hai mặt. Retry commit, hết hạn staging, hủy và crash trước commit. | Chỉ một hồ sơ commit đủ mẫu; các ca còn lại giữ gallery cũ. Chủ nhà nhìn thấy lý do loại và tự đi thử lại được. |
| AC-12 | ENR-02 | T · Rút người trong khi query đang chạy; chạy lại sau restore/model mới có cùng chiều nhưng khác preprocessing. | ID rút không còn matching, kết quả cũ không được publish, model-space khác không được so dù trùng chiều; phần chưa chuyển hiển thị trạng thái cần đăng ký lại. |
| AC-13 | POL-01 | T · Lặp cùng observation cho STOP/OBSERVE/MONITOR, gallery rỗng, body ngoài vùng, khách ra sớm. | Chỉ MONITOR và đúng điều kiện đủ mới có intent vận hành. OBSERVE có log dự kiến, không đẩy tin/hú. |
| AC-14 | POL-02 | T/D · Hai track vào vùng, đảo thứ tự detection, người quen nửa bước sau, người quen ở vùng khác, track giữa hai người chưa rõ. | Khách đi cùng giữ còi tắt; policy site chọn lịch sử/tin nhẹ đúng; mơ hồ không hú. Khách đi riêng chỉ khi đủ phiếu và hết khoảng chờ trên frame mới. |
| AC-15 | POL-03 | T · Khách đứng lâu, người quen ra trước, khách khác tới, nhận ra người quen muộn lúc tin còn pending/đã gửi. | Một lượt không báo lặp, khách kế tiếp được xét riêng, hủy đúng lượt, không gọi “đã thu hồi” với tin đã chuyển provider; không STOP nhầm lệnh của lượt khác. |
| AC-16 | ACT-01 | T/H · Adapter chỉ có guard-mode, nhầm kênh, thiết bị có pulse, cắt mạng giữa nhịp và crash sau dispatch trước ACK. Thử riêng luật alarm hãng. | Chỉ thiết bị đạt HIL cho phép auto. Pulse tự tắt trong bound đã đo, không phát lại nhịp chưa rõ, ACK khác quan sát thật. Có log thời gian, đúng đích, người quan sát và kết quả ứng xử còi gốc. |
| AC-17 | STORE-01 | T · Inject crash trước/sau rename file, giữa insert event–outbox, sau commit trước nhận lease. | Hoặc cả event+intent commit hoặc không có cả hai. Recovery dọn orphan/đánh dấu media thiếu; không phát ON/tin từ event chưa commit. |
| AC-18 | STORE-02 | T/H · Chọn metadata, ảnh sự kiện rồi tùy chọn clip/liên tục; hết retention và đầy quota giữa lượt. | Live độc lập với lưu, tua đúng thời điểm trong cửa sổ ghi, media hết hạn không còn đọc được, đúng mask/quota và bảo toàn DB; tính năng chưa cài hiển thị rõ. |
| AC-19 | MSG-01 | T/H · Link đúng điện thoại, thử push lúc khóa màn hình và Telegram đã ghép; đổi site policy khách đi cùng, opt-in ảnh và rút subscription. | Đúng người nhận, mức độ, ảnh hoặc tin chữ; deep link đến đúng event có auth. Đo trên điện thoại thật cho kênh bàn giao, không tính provider ACK là đã thấy. |
| AC-20 | MSG-02 | T · Hai worker tranh một hàng; provider từ chối 429, đã nhận rồi mất ACK, quay lại sau TTL. | Không tạo intent logic trùng, retry lỗi rõ trong TTL, trường hợp mơ hồ được ghi riêng; tin hết hạn không gửi dồn sau reconnect. |
| AC-21 | PWA-01 | D/H · Chủ nhà tự xem live, đăng ký, bật 30 phút, khóa điện thoại, mất mạng rồi mở lại. | Hiện đúng tuổi ảnh/AI, phiên chạy tại gateway, không thực thi lệnh cache, mở event đã xác thực. Đăng xuất dọn cache và ngừng stream riêng tư. |
| AC-22 | PWA-02 | D · Chủ nhà ở nhà thứ hai tự thêm camera, xem kết luận ngày/đêm, sửa kênh, tìm backup và thu quyền người lắp. | Hoàn tất bằng UI + hướng dẫn bàn giao, không cần quyền vào máy hoặc workspace của nhà phát triển. Giữ biên bản tác vụ nào cần hỗ trợ. |
| AC-23 | CFG-01 | T · Hai admin apply cùng revision; thử profile lỗi ở camera chỉ chịu một client; dời camera, rồi chỉ sửa tên hiển thị. | Một ghi thắng, ghi cũ nhận xung đột; lỗi mở lại dùng cấu hình tốt cũ. Dời camera làm vùng cần kiểm lại; sửa nhãn UI không tự hủy kết quả đo thị giác. |
| AC-24 | CAL-01 | T/A/H · Kiểm báo cáo có ground truth độc lập với detector, clip che mặt và lượt detector bỏ sót, mẫu số thiếu và điều kiện IR. | Toàn bộ lượt xuất hiện được tính, điều kiện thiếu ghi chưa đo, report có nguồn dữ liệu, camera/firmware và version đủ tái lập. |
| AC-25 | CAL-02 | T/A · Cùng clip và scope; một ứng viên vi phạm chi phí, hai ứng viên sát nhau, tất cả ứng viên fail, report đổi base revision trước Apply. | Loại vi phạm trước xếp, tie theo luật đã khóa, có lý do và phương án kế. Không đủ bằng chứng không SELECT; apply cũ bị từ chối. |
| AC-26 | CAL-03 | A/H · Stress 50 người bằng vector giả; mức ít hơn có người thật; thêm nhiều người, camera, viewer và recording cùng lúc. | Phân biệt tải tính toán và danh tính được kiểm chứng. Báo tổ hợp chịu tải, ngày/đêm và track xấu nhất. Quá tải giữ còi tắt nếu bối cảnh còn mơ hồ. |
| AC-27 | CAL-04 | T/A · Thử holdout chung frame với dev, tập 0 khách, đổi threshold sau xem kết quả, và một report SELECT dùng dữ liệu synthetic. | Tập/ranking không hợp lệ bị từ chối hoặc phải thu holdout mới; 0 khách không thể thành “0% nhầm”; schema + validator ngữ nghĩa không cho phê duyệt vượt bằng chứng. |
| AC-28 | CLD-01 | T/H · Quan sát request đã che trong hai chế độ, nhiều crop có transform, trả vector sai chiều, site A gọi endpoint site B. | Chỉ payload đã được duyệt, giới hạn kích thước/số lượng; không có gallery/tên người. Reject sai scope/model/dimension. Hai chế độ được so trên cùng lượt. |
| AC-29 | CLD-02 | T/D · Trial chưa xác minh, hết hạn trong request, quota theo byte tranh đồng thời, provider trả billing disabled, tài khoản đã nâng paid. | Không cấp request mới vi phạm, hủy hàng chờ theo TTL, không gửi sang endpoint thu phí, PWA nêu lý do. Thử bằng giả lập khi cần, không cần phát sinh thanh toán. |
| AC-30 | CLD-03 | T · Mất WAN, trả response cloud muộn sau fallback local, model mới không tương thích hoặc không có profile local đã duyệt. | Chỉ fallback theo đúng consent/profile và phiên mới; trường hợp còn lại PAUSED, vẫn xem LAN. Response cũ không ghi phiếu/không phát còi. |
| AC-31 | SEC-01 | T/I · Dùng secret giả nhận diện được, xuất log/probe/backup metadata, kiểm request thay đổi qua web và cache trình duyệt. | Secret/URL ảnh/vector không rò ra log/chẩn đoán; mutation thiếu CSRF hoặc quyền thất bại; cache shell không chứa ảnh/live; quyền stream được thu hồi. |
| AC-32 | SEC-02 | T/D · Rút quyền gửi ảnh, xóa người, restore từ bản cũ, người lắp hết thời hạn. | Pending còn hủy được bị hủy, quyền cũ không dùng được. Xóa sau snapshot được đối chiếu; thiếu bằng chứng xóa thì staging để owner duyệt lại. |
| AC-33 | OPS-01 | D/I · Mô phỏng camera offline, AI hết giờ, cloud hết trial, provider push hỏng và sân trống. | Năm trường hợp có trạng thái/reason phân biệt; gói hỗ trợ không lộ raw media/credential. Có metric theo camera và tuổi frame mới nhất. |
| AC-34 | OPS-02 | T/A · Flood frame từ một nguồn giả, renderer chậm, hết đĩa, commit DB thất bại trong lúc actuator đang hoạt động. | Queue hữu hạn, không tăng backlog vô hạn, nguồn khác còn được xét; không phát ON mới; vẫn có đường dừng và phần cứng tự hết nhịp. |
| AC-35 | OPS-03 | D/I · Restore backup trên host sạch cô lập, thử khóa sai, thiếu secret, có deletion sau snapshot. | Không vô tình gửi tin/còi/cloud. Mở được dữ liệu nhất quán với khóa đúng; số liệu RPO/RTO và mục cần ghép lại được ghi. |
| AC-36 | REL-01 | T/I · Cài sạch, nâng từ N−1, đưa gói sai chữ ký, hết dung lượng, PWA đang giữ cache cũ. | Installer xác minh manifest/chữ ký/khả năng nâng trước mutation; từ chối gói lỗi. Health sau cập nhật có frame mới, model load, gallery và event thử. |
| AC-37 | REL-02 | D/T · Dừng giữa migration, quay về phiên bản cũ có DB/gallery bất tương thích, khởi động với outbox/lệnh đã hết hạn. | Quay về bộ phần mềm + dữ liệu tương thích, giữ snapshot/lỗi, kiểm quyền/deletion, không phát lại lệnh cũ. Chủ nhà thấy khoảng dữ liệu có thể thiếu. |
| AC-38 | REL-03 | I · Đọc manifest, SBOM, notice và bảng hỗ trợ của gói thực. | Có nguồn, quyền phân phối, hash model/installer, cách báo lỗi, phiên bản hỗ trợ. Thiếu quyền source/weight thì phần đó chưa được phân phối. |
| AC-39 | PERF-01 | A/H · Đánh dấu mốc frame đủ mặt, commit, ACK, hiển thị thật; một tin không đến, một lượt chỉ thấy lưng. | Báo p95 đúng segment, số mất và mẫu số mọi lượt. P95 điện thoại không suy từ network ACK. Kiểm ngưỡng pilot đã chốt và tách cold/warm. |
| AC-40 | PERF-02 | A/H · Tải lắp thực, nhiều camera, reboot/rút mạng, ngày sang đêm và đổi trạng thái host. | Có số thời gian phục hồi, frame age, RAM/disk, số lượt và điều kiện áp dụng; thiếu chu kỳ ngày/đêm thì không bàn giao tuyên bố 24/7 đã đo. |
| AC-41 | API-01 | T · Validate OpenAPI, request/response, dư trường, source_ref không đúng adapter, lặp cùng key/khác payload, cancel hai lần, If-Match cũ. | HTTP đúng contract, 409 khác 412, lỗi có code/request_id, job terminal bất biến và source lỗi sau khi nhận job có reason trong job result. |

## 2. Bộ dữ liệu biên tối thiểu khi viết test

| Fixture | Chuỗi đầu vào xác định | Oracle |
|---|---|---|
| Vote vs duplicate | Cùng track, gallery có người. Frame seq 10 khách ở t=0; gửi lại seq 10 ở t=400. Tách ca seq 11 mới ở t=399 và t=400. | Retry không thêm phiếu. 399 ms chưa đủ, 400 ms đủ phiếu danh tính theo preset thử. Quyền phát cảnh báo còn phụ thuộc bối cảnh, vùng và thời gian chờ. |
| Top-2 theo người | A có hai mẫu cùng cao; B thấp. Thêm biến thể A/B đồng điểm. | Hai mẫu A không tự tạo cạnh tranh top-2; đồng điểm A/B → UNRESOLVED. Gallery trống → UNRESOLVED, không báo động. |
| Đi cùng và đến muộn | Đã đủ phiếu khách trong vùng, người nhà được xác nhận ở frame tại/sát biên chờ. Chạy cả hai thứ tự observation. Thử thêm khách mới khi người nhà đã rời vùng. | Nhóm đầu không hú; không để vòng lặp xét khách trước người quen trong cùng frame. Khách mới không thừa hưởng quyền của lượt cũ. |
| Thu hồi giữa hai lần kiểm | Worker lấy ảnh, sau đó STOP/đổi gallery/model; giữ CPU giả bận rồi trả kết quả. | Tại commit thấy revision/token hết hiệu lực; không ghi event hành động hoặc phát lệnh từ ảnh cũ. |
| Report chưa đo | Dùng [fixture commissioning](commissioning.example.json). Đổi action thành SELECT, hoặc đặt p95 hiển thị dù có 0 observation. | Fixture gốc hợp lệ để test đọc; hai biến thể bị từ chối. ID ứng viên được chọn nhưng không tồn tại phải bị validator ngữ nghĩa từ chối. |

## 3. Lát cắt thực hiện và cách giao việc cho coding agent

| Thứ tự | Công việc kết thúc ở đường đi dùng thật | Điều kiện để chuyển bước |
|---|---|---|
| 1 · M0 | Đọc [OpenAPI](openapi.m0.yaml) + [hợp đồng frame](INTERFACES.md). Làm job probe dùng chung code từ CLI/HTTP, replay tổng hợp rồi RTSP có credential do người lắp cấp. | AC-02/03/04/41 ở phạm vi M0, probe Yoosee có số frame thật nếu thiết bị sẵn sàng. Thiếu thiết bị thì ghi “HIL chưa chạy”. |
| 2 · M1 | Một luồng local từ camera qua gallery/phiếu/policy tới SQLite và điện thoại. PWA phải dùng API thật, cùng dịch vụ với enrollment và STOP. | Chạy regression danh tính, nhóm, retry, quyền, stale/STOP; có ít nhất một kênh điện thoại thật khi nghiệm thu pilot. |
| 3 · M2 | Thêm camera thứ hai, commissioning từ probe tới đề xuất, áp dụng và rollback config. Mở rộng heat/load/reconnect và chấm theo lượt. | Có biên bản riêng từng camera/điều kiện, test song song hai nguồn và bảng giới hạn tải. |
| 4 · M3 | Cài ở nhà khác bằng bộ cài, ghép kênh tin, thu quyền hỗ trợ, test backup/update/rollback. | Người khác thực hiện được không cần truy cập máy dev hoặc thư mục nghiên cứu. |
| 5 · M4/M5 | Từng feature cloud/recording/controls có test fault, cài đặt và tiêu chí dừng. Đánh giá trước phân phối rộng/hỗ trợ có phí. | Chỉ công bố feature đã được kiểm trên đích tương ứng, có phương án phục hồi và quyền phân phối. |

**Mẫu giao việc:** ghi mốc, ID yêu cầu + AC, entry point người dùng, dữ liệu được phép, điều kiện trước, thứ cần giao và ngoài phạm vi của issue. Agent đọc SRS, một tài liệu nghiệp vụ đúng phần và hàng AC tương ứng. Khi thay hành vi, cập nhật contract/schema, caller, migration nếu cần và test cùng thay đổi. Không tạo số liệu mô phỏng để điền vào cột hardware/holdout/điện thoại.

**Definition of done cho một lát cắt:** chạy qua entry point thực, có kết quả đạt/lỗi cho input bình thường và một ca lỗi/race liên quan, lưu bằng chứng không chứa secret, ghi rõ mốc/ID và điều chưa đo. CI cần có validator OpenAPI 3.1, JSON Schema Draft 2020-12 + format check, fixture dương/âm, kiểm liên kết Markdown và kiểm mọi ID hai chiều giữa SRS và ma trận này. Khi có ứng dụng, thêm unit/contract/replay, migration/rollback và các phép HIL tương ứng; chạy đúng phạm vi thay đổi. Trạng thái report dùng PASS / FAIL / NOT_RUN / NOT_APPLICABLE kèm thời điểm, bản app/config/model, môi trường, người hoặc job chạy và đường tới artifact.

### Kiểm lại hai artifact máy đọc

Đứng ở thư mục chứa `SPEC.md`, dùng một môi trường công cụ có `openapi-spec-validator` hỗ trợ OpenAPI 3.1 và `jsonschema[format]` hỗ trợ Draft 2020-12. Các lệnh PowerShell sau chỉ kiểm tài liệu:

```powershell
python -m openapi_spec_validator docs/spec/openapi.m0.yaml
@'
import json
from pathlib import Path
from jsonschema import Draft202012Validator, FormatChecker

def read(name):
    return json.loads((Path("docs/spec") / name).read_text(encoding="utf-8"))

schema = read("commissioning.schema.json")
Draft202012Validator.check_schema(schema)
check = Draft202012Validator(schema, format_checker=FormatChecker())
sample = read("commissioning.example.json")
check.validate(sample)
sample["recommendation"].update(action="SELECT", selected_id="local-cpu")
assert not check.is_valid(sample), "Synthetic evidence must not select a live configuration"
'@ | python -
```
