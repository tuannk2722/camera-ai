# Nghiệp vụ và chuyển trạng thái

Tài liệu này quyết định cách chuyển từ ảnh sang sự kiện, tin nhắn và lệnh vật lý. Danh mục yêu cầu nằm trong [SRS](../../SPEC.md). Các số ở bảng preset là điểm khởi đầu cho replay; hồ sơ thiết bị đã duyệt sở hữu giá trị vận hành thực tế.

## 1. Nguồn, phiên và tính mới

| Trục trạng thái | Giá trị | Ngữ nghĩa |
|---|---|---|
| Nguồn | `OFFLINE / CONNECTING / ONLINE / DEGRADED` | `ONLINE` cần ít nhất một frame mới hợp lệ và còn trong giới hạn độ cũ của profile. Lỗi decode, đứng ảnh nghi vấn, credential sai và nguồn mất là reason riêng. Nội dung cảnh tĩnh một mình chưa đủ kết luận camera treo. |
| Phiên | `STOPPED / ACTIVE / PAUSED` | Độc lập theo camera. `PAUSED` có lý do như cloud hết trial, cấu hình hết hiệu lực hoặc lỗi model. Live preview vẫn được phép khi có quyền và nguồn tốt. |
| Mục đích | `OBSERVE / MONITOR` | OBSERVE sinh quyết định dự kiến và báo cáo gắn nhãn thử; không gửi tin vận hành hoặc kích phần cứng. MONITOR chỉ thực hiện những hành động nằm trong phạm vi được duyệt. |
| Ý định vận hành | `TIMED / SCHEDULED / ALWAYS` | Phiên theo thời lượng có deadline. Lịch có múi giờ IANA của nhà. Mỗi camera chỉ có một phiên active tại một thời điểm. |
| Tình trạng tính năng | `UNTESTED / ADVERTISED / VERIFIED / UNSUPPORTED / FAULT` | Ghi riêng từng khả năng đọc hình/lamp/siren/PTZ, từng firmware và adapter. Health hiện tại và biên bản đã kiểm luôn có timestamp riêng. |

| Đầu vào hoặc biến cố | Chuyển trạng thái và tác động |
|---|---|
| Chủ nhà bật trong khi camera offline, model/nguồn dữ liệu thiếu hoặc gallery rỗng | Trả điều kiện thiếu và các thao tác còn khả dụng. Có thể xem hình, chạy probe hoặc OBSERVE khi có nguồn. MONITOR nhận diện có gallery rỗng phải trả `EMPTY_GALLERY`; không được kết luận khách chưa đăng ký. |
| Bắt đầu khi đủ điều kiện | Cấp session ID mới, reset track/phiếu, snapshot revision, ghi thời điểm bắt đầu và deadline nếu có. Lệnh lặp cùng idempotency key nhận lại kết quả cũ. |
| STOP, hết giờ hoặc hết khoảng lịch | Đánh dấu phiên mất hiệu lực trước, ngừng cấp công việc/cloud và hủy tác động chưa phát từ phiên. Yêu cầu dừng nhịp vật lý đang hoạt động theo đúng ID; tự hết nhịp trên thiết bị là lớp bảo vệ khi mất kênh. Ghi kết thúc lượt, giải phóng writer theo phiên; preview theo nhu cầu tách riêng. STOP có hiệu lực cả khi inference/worker gửi tin đang chờ mạng. |
| Chủ nhà bấm STOP trong lịch | Ghi tạm dừng thủ công cho khoảng lịch đang chạy. Chỉ bắt đầu lại bằng thao tác chủ động hoặc khoảng lịch kế tiếp. Với ALWAYS, STOP được giữ tới khi người có quyền bật lại. |
| Rớt camera rồi nối lại, đổi input/độ phân giải làm thay đổi hình học | Cấp `stream_epoch` mới, xóa phiếu và track, đóng lượt cũ, huỷ tác động chưa gửi nếu không còn căn cứ. Thay đổi hình học đánh dấu vùng cần kiểm lại. Bắt đầu xét lượt mới bằng frame mới. |
| Khởi động sau mất điện | Baseline đề xuất: kết thúc phiên TIMED. Với SCHEDULED/ALWAYS đã được chủ nhà bật tính năng khởi động lại, kiểm nguồn, config/model/gallery, lịch, hiệu lực nghiệm thu và trạng thái STOP thủ công; đạt mới tạo phiên/epoch mới. Còn thiếu điều kiện thì hiển thị lý do và giữ tác động tắt. Không tái phát lệnh cũ. |
| Mất cloud | Hủy request cũ, chuyển PAUSED hoặc mở phiên/epoch mới local theo hợp đồng fallback. Phiên có hạn giữ deadline ban đầu. |

Mọi biến cố có khóa `(site_id, camera_id, session_id, stream_epoch)`. Mỗi lần giao inference gắn `sequence, config_rev, gallery_rev, model_space, policy_rev` cùng thời hạn theo đồng hồ monotonic của gateway. Kiểm lại ngay trước commit và trước phát tác động chưa gửi. Mỗi camera nhận xử lý theo sequence tăng; response đến trễ sau sequence đã chấp nhận bị loại. Dùng UTC để ghi lịch sử và đối chiếu đồng hồ, dùng monotonic để đo span, timeout và tuổi frame trong một lần chạy. Khởi động máy tạo epoch mới; không so hai monotonic thuộc hai lần boot.

## 2. Đăng ký và so khớp

**Đăng ký.** Người có quyền xác nhận phạm vi sử dụng rồi chọn camera, người và model-space. Staging chỉ thuộc một site, một người, một phiên đăng ký và có thời hạn. PWA hiển thị tiến độ, reason loại ảnh và thao tác hủy. Chỉ lấy frame mới có duy nhất một mặt trong vùng hướng dẫn, landmarks hợp lệ, đủ kích thước, ánh sáng và độ nét. Các mẫu gần trùng hoặc lặp cùng frame chỉ được tính một lần. Đề xuất hai lượt ngắn ở vị trí thật, 10 ảnh đạt rồi giữ 5–10 mẫu đa dạng. Số mẫu phải là giá trị cấu hình công khai với người lắp.

**Commit.** Kiểm revision và tính đủ mẫu trước khi publish gallery mới trong một giao dịch. Hủy, hết TTL hoặc crash trong staging giữ nguyên gallery hoạt động. Tăng gallery revision sau commit/xóa/bổ sung có ảnh hưởng matching và vô hiệu kết quả đang bay. Sửa tên hiển thị dùng metadata version, giữ ID người. Xóa/revoke loại người khỏi tập so khớp ngay; sự kiện cũ theo chính sách ẩn danh/xóa của site. Khi thay embedding model, chiều vector, chuẩn hóa hay alignment có thay đổi không tương thích, dùng model-space mới. Chỉ bật sau re-enrollment/re-embedding có quyền và nghiệm thu. Chuyển atomically để không so vector thuộc hai không gian.

**So một quan sát.** Matching nhận vector hữu hạn, norm khác 0, đúng chiều và model-space. Chuẩn hóa L2; điểm mỗi danh tính bằng cosine cao nhất trong các mẫu của chính người đó. Gọi `s1` và `s2` là hai điểm đứng đầu của **hai danh tính**. Xếp hạng ổn định; đồng điểm giữa hai danh tính không đủ margin. Áp dụng theo thứ tự:

1. Nếu gallery rỗng, crop không tách được một mặt để so, chất lượng mặt thiếu hoặc vector không hợp lệ → `UNRESOLVED` và reason.
2. Nếu `s1 >= accept` và (chỉ có một danh tính hoặc `s1 - s2 >= margin`) → trả ngay KNOWN và ID cho mặt đó ở frame hiện tại sau kiểm SES-02. Xét độc lập từng mặt tách được, kể cả khi khung không thấy body hoặc các body chồng nhau.
3. Nếu `s1 < reject` → phiếu UNREGISTERED. Tại đúng `reject` chưa đủ căn cứ để bỏ phiếu khách.
4. Còn lại → UNRESOLVED. Kiểm cấu hình `-1 <= reject < accept <= 1`, margin dương; không bù thiếu chất lượng bằng hạ ngưỡng trong lúc vận hành.

**Theo dõi và bỏ phiếu.** Giữ tọa độ trên frame nguồn, clip crop trong biên thật, dùng phép biến đổi ngược khi letterbox/đổi kích thước. Tâm body theo vùng cho thông tin vị trí. Chỉ chuyển kết quả của mặt thành phiếu cho một track khi ghép được duy nhất với track đó. Kết quả KNOWN của mặt vẫn hiển thị tại khung mặt khi liên kết body còn mơ hồ. Xét bối cảnh đi cùng và tác động dựa trên lượt đã đủ bằng chứng. Mỗi camera có lịch cấp việc cho track lâu nhất chưa được xét. Bằng chứng dùng các frame nguồn khác nhau trong cửa sổ vote, cùng track, epoch, revision và có span thời gian đủ dài; render lại hay retry cũng là cùng frame. Mâu thuẫn nhiều ID người quen hoặc quen/khách trong cửa sổ đang dùng phải làm quyết định chưa rõ cho tới khi có chuỗi bằng chứng nhất quán mới. Mất track, nhảy epoch hoặc hết tuổi bằng chứng thì hết quyền hành động. [OpenCV YuNet/SFace](https://docs.opencv.org/4.x/d0/dd4/tutorial_dnn_face.html)

| Tham số pilot để tạo fixture | Điểm bắt đầu | Kiểm biên |
|---|---:|---|
| YOLO11n CPU | input 416, confidence 0,5 | So input 640 và cadence khác trên cùng clip; crop mặt từ frame gốc. |
| Cạnh mặt nhỏ nhất | 80 px giám sát, 100 px đăng ký | Đo ở vùng/cảnh thật; số pixel và score đo ở hai tầng khác nhau. |
| Cosine accept / reject / margin | 0,45 / 0,30 / 0,08 | Có 0, 1, 2 người trong gallery; đúng ngưỡng và ngay hai bên ngưỡng. |
| Phiếu KNOWN / UNREGISTERED | 3 frame trải ≥600 ms / 2 frame trải ≥400 ms | Test 399/400 ms, 599/600 ms; vote window tham khảo 4 s, bằng chứng đủ mới tham khảo 2 s. |
| Chờ bối cảnh đi cùng | 2 s trong phép thử ban đầu | Tính từ đầu chuỗi body ở vùng cửa đã được xác nhận ổn định. Xử lý hết observation cùng frame trước khi quyết định, chỉ xét hành động với frame mới lúc/qua biên. |

Với fixture biên, chọn số phiếu tối thiểu, span/cửa sổ và comparator như bảng trên. Cấu hình đã đo tại nhà có thể khác; lưu version và reason. Nhánh “strong-known” của ứng dụng tham khảo chưa được bật trong baseline, có thể đưa vào bảng ứng viên sau khi có holdout riêng.

## 3. Từ một track đến một lượt

- Mỗi camera có vùng nhận diện và vùng vào để xét chính sách. Lưu polygon hoặc hình chữ nhật đã chuẩn hóa theo ảnh đang có hiệu lực; điểm nằm trên biên được xem là thuộc vùng. Hình học có version, được xem lại sau khi flip/crop/di chuyển camera. Tâm body và số quan sát ổn định là tham số profile. Mặc định có thể nhận diện sớm ngoài vùng vào, nhưng chỉ xét hành động ở vùng vào. Không buộc mọi nhà có hai vùng A/B trái–phải.
- Lượt bắt đầu bằng body hợp lệ vào vùng ổn định. Mất track quá khoảng trống cấu hình, ra vùng ổn định, thay epoch hay kết thúc phiên đều đóng lượt. Tái nhập sau đó là lượt mới. Hai camera ghi hai lượt độc lập. Lượt ngắn có thể kết thúc trước khi đủ phiếu và chỉ có lịch sử.
- Bối cảnh gồm `ALONE`, `ACCOMPANIED`, `INDETERMINATE`. Đủ căn cứ đi cùng khi trong khung quan sát liên quan có body người quen đã xác nhận còn mới, cùng vùng/nhóm đã cài với khách. Người quen ở vùng khác, đã mất track hoặc bị che tới mức ghép mơ hồ không cấp quyền. Thấy người thứ hai chưa giải được quan hệ thì giữ INDETERMINATE. Việc không thấy mặt rõ của ai đó chưa chứng minh khách đi riêng.
- Một lượt khách đã được xác nhận đi cùng giữ miễn còi tới khi lượt đó kết thúc. Người quen rời vùng trước không làm khách cũ hú lại. Người mới vào sau phải được xét lại. Nếu bối cảnh đổi sau khi đã commit cảnh báo, cập nhật lịch sử có audit, hủy hàng pending của lượt đó, yêu cầu dừng nhịp đang chạy cho lượt đó. Tin đã đến nhà cung cấp được giữ với trạng thái đã biết; không giả lập thu hồi.

## 4. Bảng quyết định vận hành

Xét từ trên xuống cho mỗi lượt sau khi đã xử lý toàn bộ người trong frame. “Lưu” ở đây là metadata theo cấu hình quyền riêng tư. Ảnh/clip phụ thuộc lựa chọn của nhà. Trong tài liệu cũ, `UNKNOWN` đôi lúc chỉ khách chưa đăng ký. API mới dùng ba nhãn tách biệt dưới đây.

| Điều kiện | Phân loại trong lịch sử | Thông báo tự động | Còi AI |
|---|---|---|---|
| STOP, ảnh cũ, sai epoch/revision, camera không thuộc phiên | Diagnostic hoặc đóng lượt đang mở | Không | Tắt |
| Replay, commissioning hoặc OBSERVE | Sự kiện thử “dự kiến” tách khỏi lịch sử vận hành | Không; test kênh là thao tác riêng có nhãn | Tắt |
| Lượt ngoài phạm vi đã kiểm, thiếu điều kiện ngày/đêm hoặc vượt tổ hợp tải đã duyệt | Ghi giới hạn nghiệm thu hoặc lý do quan sát | Chỉ thông tin kỹ thuật đã chọn, không thông báo khách tự động | Tắt |
| Body thấy người nhưng thiếu mặt, gallery rỗng, quá tải hoặc danh tính mâu thuẫn | UNRESOLVED · Chưa xác định + lý do | Chỉ lịch sử | Tắt |
| Đã xác nhận KNOWN | KNOWN · Người quen | Chỉ lịch sử | Tắt |
| Khách đã xác nhận nhưng chưa vào vùng/ra sớm hoặc bối cảnh INDETERMINATE | UNREGISTERED + vị trí/bối cảnh chờ | Chỉ lịch sử khi kết thúc mà vẫn thiếu căn cứ | Tắt |
| Khách ACCOMPANIED trong vùng | UNREGISTERED + ACCOMPANIED | Theo lựa chọn site: chỉ lịch sử hoặc tin nhẹ | Tắt |
| Khách ALONE, còn trong vùng, bằng chứng mới, chờ đủ, profile đạt | UNREGISTERED + ALONE | Một cảnh báo cho lượt tới mỗi kênh/người nhận đã bật, theo lịch nhận tin | Theo cấu hình và điều kiện mục 5 |

Giờ yên tĩnh được lưu theo kênh và theo còi, với múi giờ của nhà. Khi cả kênh lẫn còi tắt, sự kiện đủ điều kiện vẫn hiện trong lịch sử.

## 5. Điều khiển vật lý

Mặc định đề xuất cho cài đặt mới là tắt còi tự động; người quen đi cùng và trường hợp chưa rõ luôn miễn còi do AI. Chủ nhà có thể chọn tự hú cho khách đi riêng sau khi có bằng chứng nghiệm thu đúng thiết bị. Phân biệt `guard_mode` (chế độ hãng), `spotlight_set`, `siren_pulse` và `stop`. Trình cài phải ghi việc luật phát hiện chuyển động sẵn có của hãng có thể tự hú độc lập. Nếu chủ nhà muốn bảo đảm cả camera im lặng cho ca miễn còi, người lắp thử cả hai đường tại chỗ.

Quyền điều khiển, `VERIFIED`, kiểm thiết bị đúng kênh, phiên/visit còn hợp lệ, TTL, giới hạn nhịp và đường tự dừng trên thiết bị là điều kiện của **lệnh còi tự động**. Lệnh kiểm thử tay có quyền riêng, nhãn TEST, nhịp hữu hạn với người quan sát tại chỗ. Pulse test cho commissioning có thể chạy ở chế độ kiểm thiết bị do người lắp/chủ nhà khởi động sau khi kiểm đúng kênh và cơ chế nhịp hữu hạn; test không tự làm tính năng thành VERIFIED. Từ chối tự động nếu chỉ có lệnh ON khóa trạng thái. Ghi ý định trước khi phát lệnh ON. STOP ưu tiên, idempotent, có thể yêu cầu tắt ngay cả khi phần lịch sử đang không ghi được; đối soát/audit khi khôi phục. Trạng thái máy nhận lệnh, adapter ACK và quan sát vật lý là các mức bằng chứng khác nhau. Khi mất phản hồi, giữ `UNKNOWN_OUTCOME`; không gửi lại nhịp ON chưa rõ kết quả.
