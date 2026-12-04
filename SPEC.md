# Camera AI cho hộ gia đình — đặc tả yêu cầu hệ thống

| Kiểm soát tài liệu | Giá trị |
|---|---|
| Định danh | CAI-SRS · bản 0.1.0 · 02/12/2026 |
| Trạng thái | Đặc tả để triển khai và kiểm chứng. Chưa có bản phát hành sản phẩm hoặc biên bản nghiệm thu tại nhà. |
| Người dùng tài liệu | Chủ sản phẩm, người lắp, người bảo trì, kỹ sư và AI agent viết code/test. |
| Đơn vị triển khai | Một hộ gia đình tự quản. Một bản phần mềm phục vụ nhiều tổ hợp camera thông qua adapter, preset và cấu hình của từng nhà. |
| Gốc của project | Thư mục chứa file này. Ví dụ trên máy phát triển là `D:\camera-ai`. Mọi đường dẫn của bản cài, test và CI phải được giải quyết tương đối hoặc qua thư mục dữ liệu cấu hình được. |

## 1. Kết quả sản phẩm phải mang lại

Người lắp đưa phần mềm đến một nhà, kết nối camera hoặc kênh đầu ghi được chủ nhà cho phép, đo khả năng thực của nguồn hình và máy, hiệu chỉnh trên các lượt đi qua, rồi bàn giao cấu hình đã kiểm. Chủ nhà dùng PWA tiếng Việt để đăng ký người quen, xem trực tiếp, bật giám sát và nhận tin khi có khách chưa đăng ký. Hệ thống giải thích được vì sao một lượt gây cảnh báo, được miễn còi hoặc chưa đủ bằng chứng. Chủ nhà có thể cập nhật, dừng và phục hồi hệ thống độc lập.

**Bề mặt sản phẩm.** Gateway trong LAN sở hữu phiên đọc camera, thư viện người quen, chính sách, lịch sử và lệnh vật lý. Điện thoại là client. Cloud tùy chọn xử lý ảnh theo phiên. App hãng tiếp tục quản các chức năng riêng. Nguồn tối thiểu cho pilot là RTSP đọc được hoặc file phát lại để phát triển. Chỉ công bố hỗ trợ một tính năng khi có bằng chứng đúng tổ hợp firmware, adapter, vị trí và điều kiện sử dụng.

**Phạm vi theo đợt.** M1 phải dùng được với một nhà và một điện thoại thật. Khả năng bàn giao cho nhà thứ hai thuộc M2–M3. Cloud, ghi liên tục và thiết bị điều khiển là các tính năng tùy chọn M4. Tính phí, dashboard quản trị tập trung nhiều nhà, huấn luyện model riêng cho mỗi nhà, truy tìm người giữa các camera, điều khiển khóa cửa và thay firmware camera nằm ngoài baseline. Một nhà có thể dùng đầy đủ phần nhận diện mà không cần còi.

### 1.1. Bản đồ tài liệu

| Đọc khi làm việc gì | Tài liệu sở hữu nội dung |
|---|---|
| Chốt phạm vi, mốc, yêu cầu, chủ thể | **SPEC.md**, đặc biệt danh mục yêu cầu mục 4. |
| Viết tracking, enrollment, bỏ phiếu, phiên, bối cảnh đi cùng và quyết định còi | [Quy tắc nghiệp vụ và chuyển trạng thái](docs/spec/DOMAIN.md) |
| Viết adapter, API, xác thực, SQLite, outbox, cloud port và PWA | [Hợp đồng thành phần và dữ liệu](docs/spec/INTERFACES.md) · [OpenAPI của lát cắt đầu M0](docs/spec/openapi.m0.yaml) |
| Viết trình cài tại nhà, bộ đánh giá, đề xuất cấu hình local/cloud và giới hạn tải | [Quy trình đo và nghiệm thu tại nhà](docs/spec/COMMISSIONING.md) · [JSON Schema kết quả](docs/spec/commissioning.schema.json) · [Fixture tổng hợp](docs/spec/commissioning.example.json) |
| Đóng gói, kiểm tra riêng tư, mất mạng, cập nhật, backup/restore, ngừng sử dụng | [Vận hành và phát hành](docs/spec/OPERATIONS.md) |
| Chọn một lát cắt để code và xác định khi nào xong | [Ma trận nghiệm thu và hướng dẫn cho agent](docs/spec/VERIFICATION.md) |

**Cách đọc quy phạm.** Mỗi dòng có mã yêu cầu ở mục 4 là nghĩa vụ tại mốc ghi trong dòng. “Khi bật” chỉ áp dụng cho tính năng chủ nhà chọn và adapter hỗ trợ. Quy tắc chi tiết thuộc đúng tài liệu trong bảng trên; OpenAPI và JSON Schema quyết định tên trường, kiểu và enum trong phạm vi ghi trên chúng. Quyết định nghiệp vụ thuộc chủ nhà ở bảng dưới. Khi sửa đặc tả, cập nhật cả yêu cầu, hợp đồng liên quan và ca nghiệm thu trong cùng thay đổi. Preset, ví dụ số, tài liệu hãng và bản nghiên cứu là đầu vào để đo. Chúng không tự cấp quyền vận hành tại nhà khác.

## 2. Người tham gia và các quyết định gốc

| Nguồn | Quyết định dùng để thiết kế |
|---|---|
| U1 · Quyền sở hữu | Mỗi nhà tự quản tài khoản, dữ liệu người quen, kênh nhận tin, nơi xử lý và quyền hỗ trợ. Chủ nhà có quyền thu hồi. |
| U2 · Thiết bị | Camera có nguồn video phù hợp được thử theo quy trình chung. Spotlight, còi, PTZ, playback hãng, substream và giao diện discovery được kiểm từng chức năng. |
| U3 · Danh tính | Phải phân biệt người quen, khách chưa đăng ký và trường hợp chưa rõ. Người chưa rõ không kích báo động. |
| U4 · Khách đi cùng | Khách đi cùng người quen không kích còi. Từng nhà chọn chỉ lưu hoặc gửi tin nhẹ. |
| U5 · Trải nghiệm | PWA là nơi quản lý AI, camera và lịch sử; chủ nhà chọn kênh thông báo. Theo sự kiện là kiểu lưu mặc định. Ghi liên tục là lựa chọn riêng. |
| U6 · Chi phí | Cho chạy tại chỗ hoặc cloud tùy nhà. Với bản gia đình, số tiền thực trả cho dịch vụ AI cloud phải bằng 0. Hết điều kiện miễn phí thì dừng cloud. |
| U7 · Hiệu năng | Đo trước khi đề xuất. Chưa ấn định số người quen, người đồng thời, số camera, ngân sách phần cứng hay model tối ưu chung. |
| U8 · Vòng đời | Gia đình dùng trước. Bản cài phải bảo trì, cập nhật và khôi phục được. Dự kiến có thể mở nguồn hoặc cung cấp hỗ trợ có phí về sau. |

**Vai trò.** Chủ nhà duyệt cấu hình, gallery, kích hoạt hành động và phát hành tại nhà. Thành viên có quyền xem theo phạm vi được cấp. Người lắp nhận quyền tạm để đo, không đương nhiên được xem mẫu người quen. Nhà phát triển phân phối phần mềm và cập nhật, không có tài khoản mặc định vào nhà. Gateway dùng credential thiết bị riêng. Nhà cung cấp push, Telegram hoặc cloud chỉ nhận phần dữ liệu mà nhà đã chọn và cho phép.

**Hai mặc định thiết kế để agent có thể triển khai phiên đầu.** Nhà mới chỉ gửi tin khách đi riêng qua kênh đã ghép. Auto-còi cần chủ nhà bật riêng sau nghiệm thu. Sau mất điện, phiên hẹn giờ kết thúc. Nhà muốn tự khởi động lại lịch/24 giờ phải chọn hành vi đó khi cài, sau đó hệ thống kiểm lại điều kiện và tạo phiên mới. Đây là mặc định có thể cấu hình, với giới hạn U3/U4/U6 luôn được giữ.

**Từ vựng.** *Site* là một nhà. *Camera* là một nguồn vật lý hoặc một kênh NVR có ID ổn định. *Epoch* là một chuỗi đọc liên tục, tách lại khi mất tính liên tục. *Track* theo một người trong một epoch. *Lượt* là một lần track hiện diện trong vùng theo chính sách của camera. *Gallery* là các mẫu đăng ký đã commit của một nhà. *Hồ sơ đã kiểm* là cấu hình cùng phạm vi, phiên bản, điều kiện và bằng chứng đã duyệt; mỗi điều kiện ngày/đêm có thể có kết luận khác nhau.

## 3. Nền chứng cứ và các lựa chọn triển khai

| Bằng chứng đã rà | Hệ quả cho project mới |
|---|---|
| Bản nháp `yoosee-ai`, blueprint 0.2, hai script trong `research&test`, hai ghi chú tích hợp, ba ảnh thiết bị và bảy ảnh app. Camera Courtyard ghi firmware 25.0.0.66. Phiên lịch sử đã dùng RTSP TCP 554, media H.264 qua RTP/UDP, path `/onvif1`, không thẻ. Thẻ cũ từng làm mất kết nối. | Dùng làm ca phần cứng đầu. Ưu tiên một upstream và UDP ở preset này. Đo chiều ảnh đã giải mã vì SPS quảng bá 720p và log FFmpeg từng báo 1080p. Chưa xác minh substream, ONVIF điều khiển, model SoC, còi hoặc spotlight qua phần mềm. Ảnh app có buzzer một phút và có sân IR; chưa có người trong ảnh đó để đo mặt. |
| POC YOLO11n CPU, class người, input 416, confidence 0,5; hai script là GUI tương tác. Báo cáo lịch sử khoảng 10–13 FPS xử lý. Phép đo offline của blueprint trên ảnh tổng hợp cho YOLO p95 39,94 ms ở 416 và 73,75 ms ở 640. YuNet/SFace đã nạp, trả embedding 128 chiều trên đầu vào tổng hợp. | Đây là mốc so sánh đầu. Thời gian gọi model không phải p95 đến điện thoại hoặc độ chính xác ở cổng. Khởi tạo lại dependencies, runtime và manifest ở project chính. |

Baseline kỹ thuật để triển khai đầu tiên là Python, FastAPI theo module, SQLite tại nhà, OpenCV/FFmpeg, một scheduler AI công bằng, PWA cùng origin và installer pilot trên Windows x64. Bố trí nhiều tiến trình, engine GPU hay media relay được quyết định bằng benchmark. Thêm adapter thuộc khả năng công bố của đúng firmware; ONVIF xác nhận conformance theo phiên bản sản phẩm. Frigate minh họa cách dùng lại một nguồn để phân phối hình; đây cũng là cách tránh phụ thuộc vào số client trực tiếp của camera. [ONVIF Conformant Products](https://www.onvif.org/conformant-products/) · [ONVIF Profile T](https://www.onvif.org/profiles/profile-t/) · [Frigate Restream](https://docs.frigate.video/configuration/restream/)

## 4. Danh mục yêu cầu

Mốc là lần đầu yêu cầu cần đạt; các mốc sau phải giữ hành vi đó. Với một dòng có hai mốc, phần mở rộng được ghi tường minh. Mã AC dẫn tới một hàng trong [ma trận kiểm chứng](docs/spec/VERIFICATION.md). Mã U chỉ nguồn quyết định ở mục 2.

| ID | Mốc · nguồn | Kết quả cần quan sát | Kiểm |
|---|---|---|---|
| SYS-01 | M1 · U1 | Một cài đặt sở hữu đúng một site; mọi lần đọc live, gallery, sự kiện, media và điều khiển đều xét site và quyền từ phiên đã xác thực. | AC-01 |
| SYS-02 | M0 · U2,U8 | Adapter replay và RTSP phải chạy từ checkout độc lập. Model, dependencies, cấu hình và đường dẫn người dùng được khai báo; mất tài nguyên phải báo đúng nguyên nhân. | AC-02 |
| CAM-01 | M0 · U2 | RTSP thủ công và replay phát cùng hợp đồng frame; ghi kích thước runtime, đồng hồ, thứ tự và nguồn. Replay mặc định chỉ tạo kết quả thử. | AC-03 |
| CAM-02 | M0 · U2,U7 | Preview, phép đo và AI dùng chung một upstream trên mỗi luồng đã chọn. Transport khác nhau giữa camera phải độc lập. | AC-04 |
| CAM-03 | M0/M2 · U2,U7 | Nguồn lỗi phải đóng/mở lại với timeout và epoch mới. Ở M2, một nguồn hỏng không chặn các nguồn khác. | AC-05 |
| CAM-04 | M0/M2 · U2 | Lưu năng lực theo tính năng/firmware/bằng chứng. M2 hỗ trợ thêm một họ thiết bị hoặc đầu ghi thực qua preset/adapter và xác minh đúng kênh. | AC-06 |
| SES-01 | M1/M3 · U5,U8 | Có bắt đầu/dừng/phiên có hạn ở M1; lịch hoặc 24/7 ở M3. Khi mất điện, STOP hoặc hết giờ phải tuân thủ bảng phiên. | AC-07 |
| SES-02 | M1 · U3,U4 | Công bố inference chỉ khi camera, epoch, session, revision, thời gian và phạm vi còn hợp lệ ở thời điểm commit. | AC-08 |
| VIS-01 | M1 · U3,U7 | Xét từng mặt trên ảnh nguồn kể cả khi thiếu body hoặc có nhiều người. Đánh giá chất lượng, ghép với track khi đủ căn cứ, cấp lượt công bằng và trả nguyên nhân khi thiếu mặt, mơ hồ hoặc quá tải. | AC-09 |
| VIS-02 | M1 · U3 | Trả danh tính người quen cho từng mặt ngay ở frame đạt tiêu chí so khớp giữa các danh tính phân biệt. Xác nhận danh tính cho lượt bằng phiếu trên các frame khác nhau của cùng track. | AC-10 |
| ENR-01 | M1 · U1,U3 | Người có quyền đăng ký bằng camera thật, xem tiến độ/lý do loại mẫu, commit hoặc hủy staging; retry không nhân đôi hồ sơ. | AC-11 |
| ENR-02 | M1 · U1,U3 | Đổi tên, bổ sung, xóa/rút mẫu và thay model xử lý đúng revision, model-space và lượt đang chạy; mẫu rút hết hiệu lực ngay. | AC-12 |
| POL-01 | M1 · U3,U4 | Phiên quan sát chỉ mô phỏng. Trong phiên giám sát, các ca quen/chưa rõ/ngoài vùng/không đủ bằng chứng tuân bảng quyết định. | AC-13 |
| POL-02 | M1 · U4 | Cùng vùng và lượt với người quen đủ bằng chứng thì khách được miễn còi; tin nhẹ theo lựa chọn nhà. Bối cảnh mơ hồ giữ còi tắt. | AC-14 |
| POL-03 | M1 · U3,U4 | Một lượt có định danh ổn định. Khách mới được xét riêng; người quen nhận ra muộn chỉ hủy tác động còn hủy được của đúng lượt liên quan. | AC-15 |
| ACT-01 | M4 · U2,U4 | Chỉ thực thi lệnh vật lý đủ quyền, đúng khả năng đã thử. Tách canh gác hãng, bật đèn, còi hữu hạn và STOP. Tình trạng ACK, quan sát thật và kết quả chưa rõ phải phân biệt được. | AC-16 |
| STORE-01 | M1 · U5,U8 | Ghi quyết định và outbox nguyên tử, tham chiếu media nhất quán; crash giữa các bước được đối soát sau restart. | AC-17 |
| STORE-02 | M1/M4 · U1,U5 | Mặc định lưu theo sự kiện, áp quyền, quota và retention. M4 có thể bật clip hoặc liên tục sau đo dung lượng và thử playback. | AC-18 |
| MSG-01 | M1/M3 · U4,U5 | Ít nhất một kênh thật ở M1. Bản bàn giao M3 cho chủ nhà chọn Web Push, Telegram hoặc chỉ local; ảnh gửi ngoài cần có lựa chọn riêng. | AC-19 |
| MSG-02 | M1 · U5,U8 | Delivery theo sự kiện/kênh/người nhận, có TTL, chống trùng logic và phân loại lỗi hoặc trạng thái gửi mơ hồ. | AC-20 |
| PWA-01 | M1 · U3,U5 | PWA tiếng Việt có live, trạng thái có tuổi dữ liệu, quản người quen, xem sự kiện, bắt đầu/dừng phiên; khóa điện thoại không dừng worker. | AC-21 |
| PWA-02 | M2/M3 · U1,U7,U8 | Trình lắp thể hiện năng lực từng camera, lý do cấu hình được đề xuất. Ở M3 chủ nhà tự bàn giao, quản quyền, kênh tin và bảo trì từ giao diện tài liệu hóa. | AC-22 |
| CFG-01 | M0/M2 · U2,U7 | Cấu hình giải được về một revision. M2 hỗ trợ xem diff, áp dụng có điều kiện, hồi cấu hình tốt gần nhất và vô hiệu đúng phép đo bị ảnh hưởng. | AC-23 |
| CAL-01 | M0/M2 · U7 | M0 lưu báo cáo probe; M2 đo nguồn, cảnh, máy, mạng, nhóm và holdout có nhãn theo lượt. Mỗi kết luận có phạm vi và mẫu số. | AC-24 |
| CAL-02 | M2/M4 · U6,U7 | So cấu hình trên cùng dữ liệu, loại theo ràng buộc trước khi xếp hạng. M4 đưa các ứng viên cloud đủ điều kiện vào cùng quy trình, chủ nhà duyệt trước áp dụng. | AC-25 |
| CAL-03 | M2 · U3,U7 | Công bố tổ hợp tải đã thử (camera, số người đồng thời, gallery, chế độ, điều kiện), tách số đo synthetic và người thật. | AC-26 |
| CAL-04 | M2 · U3,U7 | Khóa model/gallery/config trước holdout, mẫu thiếu phải trả chưa đo; báo cả chất lượng trên mọi lượt và trên lượt đủ mặt. | AC-27 |
| CLD-01 | M4 · U1,U6 | Hỗ trợ thử chế độ gửi crop và chế độ gửi frame có giới hạn theo hợp đồng; matching, chính sách, lệnh và gallery ở nhà. | AC-28 |
| CLD-02 | M4 · U6 | Chỉ cho xử lý cloud khi còn bằng chứng loại tài khoản tự dừng ở mức thực trả 0; ngừng cấp request khi hết/không xác minh được. | AC-29 |
| CLD-03 | M4 · U3,U6 | Kết quả trễ/khác phiên bị loại. Khi cloud dừng, chỉ fallback local đã đo, tương thích và được chủ nhà chọn; nếu không thì báo AI tạm dừng. | AC-30 |
| SEC-01 | M1 · U1 | Mật khẩu, token, URL riêng và ảnh/embedding được bảo vệ ở API, log, thiết bị, browser cache và chẩn đoán. | AC-31 |
| SEC-02 | M1/M3 · U1,U8 | Thu hồi quyền/dữ liệu có hiệu lực với xử lý mới. M3 có quy trình xóa, xuất, khôi phục và thu hồi quyền hỗ trợ theo nhà. | AC-32 |
| OPS-01 | M0/M3 · U7,U8 | M0 phân biệt nguồn/decoder/AI/trạng thái bật. M3 có health, metric, audit và gói chẩn đoán chủ nhà kiểm trước khi xuất. | AC-33 |
| OPS-02 | M1/M2 · U4,U7 | RAM/queue hữu hạn, quá tải làm giảm chất lượng có thể quan sát. Disk đầy hoặc lỗi commit không được sinh cảnh báo vật lý mới. Kiểm đồng thời nhiều camera ở M2. | AC-34 |
| OPS-03 | M3 · U1,U8 | Sao lưu nhất quán có khóa chủ nhà giữ, diễn tập phục hồi cô lập rồi đối soát quyền, dữ liệu đã xóa và tác động chờ gửi. | AC-35 |
| REL-01 | M3 · U8 | Có gói cài xác minh nguồn gốc, manifest, changelog, phiên bản tương thích và quy trình cập nhật từng nhà có preflight. | AC-36 |
| REL-02 | M3 · U8 | Update lỗi có đường rollback cả dữ liệu tương thích, giữ bằng chứng và hủy lệnh quá hạn trước khi vận hành lại. | AC-37 |
| REL-03 | M3/M5 · U8 | Khi phân phối, phải xác định quyền dùng source, weights, dependency và codec. Trước hỗ trợ có phí phải công bố phạm vi hỗ trợ, chính sách dữ liệu và vòng đời bản phát hành. | AC-38 |
| PERF-01 | M1/M2 · U3,U7 | Đo trễ camera → quyết định → điện thoại ở M1; M2 dùng mẫu số, p95 và điều kiện pilot đã khai báo để quyết định phạm vi bàn giao. | AC-39 |
| PERF-02 | M2/M3 · U7,U8 | Đo phục hồi, tài nguyên, tính mới và suy giảm theo từng nguồn ở tải cam kết; chạy qua vòng ngày/đêm nếu bàn giao 24/7. | AC-40 |
| API-01 | M0/M1 · U1,U8 | Public surface của gateway có version, lỗi có kiểu, validation và semantics retry rõ ràng. M1 bổ sung phân quyền web, CSRF và kiểm revision cho ghi đồng thời. | AC-41 |

## 5. Mốc phát triển và quản lý thay đổi

| Mốc | Sản phẩm để nghiệm thu | Giới hạn công bố |
|---|---|---|
| M0 · nguồn video | Một giao diện nguồn cho RTSP và replay, công cụ probe, trạng thái nguồn, fixture tổng hợp, trace frame và CLI/API chạy trên máy dev. | Chỉ công bố các phép đo về đường hình đã chạy. |
| M1 · một nhà | Phiên giám sát local, đăng ký người quen, policy đi cùng, PWA, ảnh sự kiện và một kênh điện thoại. | Bàn giao pilot theo từng điều kiện đã đo. Có chế độ quan sát khi chưa đủ số liệu. |
| M2 · nhiều camera | Adapter/preset thứ hai, cô lập nguồn, commissioning, giới hạn tải, báo cáo đề xuất và kiểm tra chéo trên thiết bị thực. | Hai biến thể cùng tên hãng chưa đại diện cho mọi camera khác. Ghi chính xác họ thiết bị/firmware đã thử. |
| M3 · bản cài gia đình | Hai kênh tin có thể chọn, vai trò/quyền hỗ trợ, backup, cài sạch, update, rollback, hướng dẫn bàn giao nhà thứ hai. | Chủ nhà tự làm được các tác vụ quản trị đã công bố. |
| M4 · phần mở rộng | Cloud 0 đồng theo phiên; clip/ghi liên tục; actuator theo khả năng. Các tính năng này có thể phát hành riêng. | Muốn bật tính năng nào phải có contract, kiểm lỗi, bằng chứng và đường dừng riêng cho tính năng đó. |
| M5 · phân phối rộng | Giấy phép, danh mục hỗ trợ, quy trình sự cố/bảo trì, ngừng hỗ trợ và chính sách dữ liệu. | Hợp đồng hỗ trợ phản ánh đúng khả năng đã đo. |

**Các điểm chưa định trước:** tên camera thứ hai, tải mục tiêu, OS ngoài Windows pilot, nhà cung cấp/region cloud đủ điều kiện của từng hộ, số ngày lưu theo nhà và giấy phép mã nguồn chủ dự án sẽ chọn. Các tham số camera được quyết định qua commissioning. Quyết định thay quyền sở hữu dữ liệu, ngân sách thực trả, điều kiện hú còi, API công bố hoặc định dạng model/gallery cần bản sửa đặc tả có phân tích tác động trước khi đưa vào bản ổn định.

Cấu trúc tài liệu theo cách tách nhu cầu, yêu cầu hệ thống, giao diện, giới hạn, kiểm chứng và truy vết. NASA mô tả ma trận đối chiếu từng yêu cầu với cách kiểm; ISO/IEC/IEEE 29148 mô tả thực hành và sản phẩm thông tin của kỹ nghệ yêu cầu. Đây là các nguồn cho cách viết và kiểm soát phiên bản đặc tả. [ISO/IEC/IEEE 29148](https://www.iso.org/standard/72089.html) · [NASA Systems Engineering Handbook, phụ lục C và D](https://www.nasa.gov/reference/system-engineering-handbook-appendix/)
