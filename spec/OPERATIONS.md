# Vận hành, bảo vệ dữ liệu và phát hành

Tài liệu này áp dụng khi chạy pilot và khi bàn giao bản cài. Chủ nhà duyệt quyền, dữ liệu và cấu hình. Người lắp xác nhận hành vi vật lý tại chỗ. Nhà phát triển duy trì artifact, ma trận hỗ trợ và quy trình sửa lỗi. Một người có thể giữ cả ba vai trò ở nhà mình.

## 1. Cấu hình và triển khai

| Lớp | Chủ sở hữu và cách thay |
|---|---|
| Bản phát hành | Schema, giá trị mặc định, giới hạn hữu hạn, phiên bản adapter/model, giấy phép và migration do release sở hữu. |
| Preset camera | Hãng/model hoặc họ, firmware, bằng chứng, transport/codec, timeout và quirk. Preset cung cấp gợi ý; `VERIFIED` thuộc kết quả cài tại nhà. |
| Cấu hình nhà | Múi giờ, phân quyền, compute, điều kiện trial, retention, lịch hoạt động, giờ yên tĩnh, kênh nhận, lựa chọn tin đi cùng. |
| Camera/vị trí | Camera/kênh, secret ref, transport, vùng, mask, geometry rev, hồ sơ ngày/đêm, workload, actuator được phép. |
| Dữ liệu đo và phê duyệt | Report hash/ID, scope, candidate, actor duyệt và base revision. Lưu bất biến, liên kết với effective config. |

Giá trị theo camera ghi đè site, site ghi đè preset, preset ghi đè default đối với khóa cho phép. Các giới hạn quyền riêng tư, 0 đồng, hành vi miễn còi và guard phần cứng vẫn áp dụng sau khi merge. Kiểm schema, range, capability, model-space, endpoint ref và diff trước apply. Khi chỉ có một phiên đọc được, đóng nguồn cũ trong cửa sổ bảo trì, thử profile mới, khởi tạo lại profile tốt gần nhất nếu thất bại. Apply/rollback xảy ra theo revision; hai admin sửa đồng thời thì một thao tác phải nhận lỗi xung đột có thể xử lý.

**Gói cài.** Windows x64 là mục tiêu pilot. Cài được ở đường dẫn khác ổ D:, với tài khoản dịch vụ có quyền phù hợp, không dựa vào Python/virtualenv của máy phát triển. Tách file chương trình, dữ liệu state, media, secret và log. Khi cần model tải riêng, manifest ghi origin, hash, kích thước, license và lỗi `MODEL_MISSING` khi máy offline chưa có model. Chế độ LAN vẫn hoạt động không Internet sau khi tài nguyên cần thiết đã ở máy. Thiết lập HTTPS để điện thoại tin cậy, kiểm Wi-Fi và 4G nếu bàn giao remote; remote có thể qua VPN hoặc endpoint xác thực tại nhà. Cổng camera, DB và bộ điều khiển không có listener public mặc định.

## 2. PWA và vận hành hằng ngày

- **Camera:** hiện nguồn, tuổi ảnh cuối, AI đang bật/tắt/paused, compute thật, hạn phiên, lý do bị chặn. Ảnh stale có timestamp. Người dùng có thể xem live riêng khi AI tắt. Nút đèn/còi dựa vào capability thực và quyền; tác vụ chưa có trên thiết bị hiển thị lý do.
- **Người quen:** owner hoặc người có quyền chọn đúng camera, đăng ký hai lượt, xem tiến độ và lý do loại, bổ sung/xóa. Hiển thị ảnh live để người cầm điện thoại nhìn được góc thực của camera sân.
- **Sự kiện:** bộ lọc thời gian/camera/nhãn, ảnh theo quyền, đúng người được đánh dấu, trạng thái kênh và lệnh thực, múi giờ của nhà. Một click từ push đi đúng event sau khi xác thực. Kênh ngoài chỉ nhận ảnh khi chủ nhà đã chọn; mặc định gửi nội dung tối thiểu.
- **Bảo trì:** ngày trial còn hiệu lực, byte/request, tình trạng ổ đĩa, backup, bản phát hành, calibration cũ, trạng thái chẩn đoán. Có chế độ OBSERVE khi dữ liệu thật chưa đủ, kèm lý do cần thu thêm.
- **Offline và push:** service worker có cache version cho vỏ app; không cache response gallery, live, secret, ảnh/bằng chứng hoặc xếp lệnh vật lý khi mất kết nối. Khi logout/xóa quyền thì dọn dữ liệu trình duyệt liên quan và ngừng stream. Web Push theo từng subscription; iOS/iPadOS hỗ trợ cho web app đã thêm vào Màn hình chính từ 16.4, xin quyền qua thao tác người dùng. Kiểm Android và iPhone thực, payload thông báo chỉ chứa dữ liệu phù hợp màn hình khóa. [WebKit Web Push](https://webkit.org/blog/13878/web-push-for-web-apps-on-ios-and-ipados/)

## 3. Sự cố, giám sát và mục tiêu vận hành

| Tín hiệu | Hành vi cần thấy | Phép khôi phục của người vận hành |
|---|---|---|
| Mất nguồn, mật khẩu sai, H.264 lỗi hoặc ảnh đứng | Reason khác nhau. Reconnect có backoff/jitter, retry credential có giới hạn. Mất liên tục thì reset epoch. | So credential và profile với app, kiểm một upstream, chọn transport đã đo. Xác minh đầu ra mới có chuyển động thật. |
| Tuổi frame tăng, máy nóng hoặc hết ngân sách embedding | Queue hữu hạn theo camera, drop frame cũ, fairness giữa camera/track. Ghi số drop, tuổi ảnh, scene vượt tải. Bảo toàn ưu tiên STOP và giữ còi tắt khi mơ hồ. | So lại với envelope, giảm viewer/cadence, đổi profile/runtime rồi rerun phần hiệu năng liên quan. |
| Mất WAN, cloud quá hạn, provider push bị thu hồi | Local đã có model tiếp tục xử lý LAN. Hiển thị phân biệt `CLOUD_PAUSED`, mất camera và lỗi kênh tin. Tin chưa gửi có TTL; không gửi dồn tin đã hết hạn. | Đổi credential hoặc re-subscribe; cloud chỉ trở lại với entitlement còn hợp lệ. Test điện thoại bằng tin có nhãn. |
| Media quota hoặc đĩa đầy | Dọn file hết hạn trước, giữ dung lượng dành cho DB theo cấu hình, degrade có trạng thái. Ghi media thất bại chưa chắc làm event thất bại; DB commit thất bại chặn tác động ON mới. | Xem quota/retention, đối soát orphan, thử ghi event + đọc lại, chỉ sau đó resume. |
| Crash giữa commit, gửi, ACK hoặc restore | Khôi phục DB nhất quán, xử lý trạng thái gửi mơ hồ, hủy tác động cũ/hết hạn. Khởi tạo epoch mới. | Đọc audit đã che, so delivery lease, kiểm thủ công khi provider chưa xác nhận. |

**Số liệu tối thiểu:** liveness process, readiness từng nguồn/model/DB, frame mới gần nhất, lỗi mở/đọc theo reason, thời gian reconnect, queue/drop, tuổi frame, thời gian từng tầng, ratio chất lượng và số lượt theo camera/điều kiện, latency delivery, event pending cũ nhất, bytes/credit cloud, dung lượng trống, backup/restore gần nhất. Dùng ID kỹ thuật trong log; không dùng tên/ảnh người làm nhãn metric. Giờ không có người khác với mất camera. Health hoặc response 200 của API không thay thử full path.

**Mốc thử ban đầu** (chủ nhà chốt trước nghiệm thu, lưu cùng report): thử mất WAN 60 s và mất nguồn camera một lần, đo từ lúc nguồn khả dụng trở lại tới frame mới hợp lệ; đo cả số camera còn hoạt động. Gate cứng là không dùng lại frame/phiếu/lệnh cũ và không đẩy ảnh đã hết hạn. Mục tiêu thời gian phục hồi, FPS, RAM và số người/camera phụ thuộc tổ hợp; không đặt SLA chung cho mọi nhà. Profile 24/7 cần chạy qua ngày và đêm có tải. Profile demo timed có thể kết thúc ở mức đo ngắn kèm phạm vi ghi rõ.

## 4. Dữ liệu, quyền và rời hệ thống

| Loại dữ liệu | Mặc định và vòng đời |
|---|---|
| Hình live, mẫu đang xét, embedding query | Ở RAM trong phạm vi xử lý. Giải phóng khi xong/hết hạn. Chỉ giữ ảnh sự kiện nếu cấu hình cho phép. Không log body/embedding. |
| Mẫu đăng ký và gallery | Lưu theo site trong thư mục/DB hạn chế quyền, chỉ sau đồng ý/commit. Cho xóa và đăng ký lại; giữ version model. Ảnh enrollment gốc chỉ giữ nếu có lựa chọn cụ thể. |
| Ảnh/clip/sự kiện | Mặc định theo sự kiện, cho phép metadata-only. Điểm đầu có thể chọn ảnh 7 ngày, sự kiện 30 ngày; UI hiển thị effective retention và quota. M4 clip cần khoảng đệm trước/sau hữu hạn; liên tục theo lịch ghi đã bật trong phạm vi phiên, chia đoạn, quota, tua ngẫu nhiên và dọn cả metadata. Thử đầy đĩa. |
| Secret, subscription, liên kết và audit | Kho secret OS/file cấp quyền riêng cho service. Session quản trị thu hồi được. Subscription theo người nhận; token media có hạn, scope hẹp, ứng dụng kiểm quyền. Audit ghi ai đổi consent/camera/gallery/cấu hình/update/command. |
| Chẩn đoán và hỗ trợ | Xuất bản đã che IP/ID riêng, URL, token, payload và đường dẫn nhận dạng; mặc định chỉ có version/metrics/reason/mốc giờ. Người lắp được cấp quyền tạm có phạm vi và tự hết hạn; chủ nhà thu hồi ngay khi bàn giao. |

Chủ nhà duyệt riêng việc đăng ký sinh trắc, chuyển ảnh/crop ra cloud, gửi ảnh qua Telegram và cung cấp dữ liệu hỗ trợ. Trường cấu hình “cho cloud” không tự cho phép gửi ảnh Telegram. Rút đồng ý làm mất quyền dispatch mới, hủy pending trong phạm vi còn hủy được và ghi vấn đề cần xóa bên ngoài nếu dữ liệu đã rời nhà. Khi tháo hệ thống: dừng phiên/ghi/cloud, thu hồi bot/subscription/quyền hỗ trợ, cho xuất dữ liệu được phép, xóa theo lựa chọn và công bố thời điểm hết hạn backup. Với dịch vụ dùng chung về sau, phải có kiểm thử tenant isolation ở authorization, storage, log và kênh gửi. Trước cung cấp có phí tại Việt Nam, rà lại phạm vi dữ liệu thực tế, vai trò các bên và nghĩa vụ tương ứng. [Luật Bảo vệ dữ liệu cá nhân](https://vanban.chinhphu.vn/?docid=214590&pageid=27160&typegroupid=3) · [Nghị định 356/2025/NĐ-CP](https://vanban.chinhphu.vn/default.aspx?docid=216387&pageid=27160)

## 5. Release, backup, restore và rollback

1. **Định danh:** tag app bất biến, version API/PWA/cache, schema DB, schema config, adapter/preset, model-space, manifest và calibration độc lập. Khóa dependency, checksum, SBOM, license, identity ký release, changelog, phiên bản N−1 còn hỗ trợ và hướng dẫn migration. Kiểm signature + digest trước kích hoạt, hash đơn thuần không xác thực tác giả. Rà quyền source của nhóm tham khảo trước khi tái phân phối; kiểm từng license weight/wrapper/FFmpeg build và cách phân phối YOLO trước phát hành. [Ultralytics Licensing](https://www.ultralytics.com/license) · [NIST SSDF](https://csrc.nist.gov/pubs/sp/800/218/final)
2. **Trước release:** CI kiểm offline unit/contract/replay, migration từ bản được hỗ trợ, cài sạch, rollback; chạy trên nhà phát triển và một tổ hợp firmware khác trước mời các nhà còn lại. Phân biệt test software, test điện thoại thật và cơ chế tự dừng còi thật. Bản cài giữ kênh stable/pilot tách biệt, hiện lỗi đã biết; từng nhà chọn thời điểm.
3. **Preflight:** kiểm disk, DB, credential refs, model/gallery và tương thích PWA cũ. Vào maintenance, chặn lệnh mới, STOP/hết nhịp, dừng writer đúng mốc. Sao SQLite bằng Backup API hoặc snapshot nhất quán, phối hợp media/config/gallery/receipt/secret cần ghép lại. Backup có mã hóa, verify hash và thử mở. Chép riêng file DB đang ghi WAL có thể mất giao dịch. [SQLite Backup API](https://sqlite.org/backup.html)
4. **Kích hoạt:** chuyển gói và migration có journal; kiểm DB/model, frame mới từng camera, đếm gallery, PWA, tạo thử event và kênh đã chọn. Tắt còi tự động cho tới khi profile hợp lệ và chủ nhà/luật phiên cho tiếp tục. Khi PWA giữ JS/cache bản cũ, tương thích trong cửa sổ hỗ trợ hoặc yêu cầu reload trước mutation. Tránh đổi giao diện giữa enrollment.
5. **Rollback:** nếu schema tương thích thì quay binary/model/config đã ký tương thích. Nếu bất tương thích thì dừng writer, giữ bản trạng thái lỗi, khôi phục bộ dữ liệu đồng mốc sang vùng riêng, đối soát rồi chuyển. Ghi rõ sự kiện sinh sau snapshot có thể phải nhập lại; không phát còi cũ hoặc retry delivery đã gửi chưa rõ. Thông báo phiên bản đang chạy và kết quả kiểm. Firmware hãng là vòng đời riêng.
6. **Diễn tập restore:** backup/mã khôi phục thuộc chủ nhà, tách khỏi máy hỏng. Thử ở máy cô lập với push/còi/cloud tắt; kiểm schema/hashes, sample count, mask và quyền; đối chiếu các lần revoke/delete sau snapshot trước cho phép matching. Khi thiếu nhật ký xóa mới hơn thì giữ gallery ở staging để chủ nhà rà lại. Chủ nhà chọn mức mất dữ liệu chấp nhận (RPO) và thời gian khôi phục (RTO); ví dụ backup mỗi ngày và diễn tập phục hồi trong một giờ chỉ là mục tiêu ban đầu. Ghi kết quả đo, lần diễn tập và người giữ khóa.

**M5:** trước hỗ trợ có phí phải có danh sách OS/camera/firmware/tính năng đã thử, cách tiếp nhận lỗi và vấn đề bảo mật, thời hạn hỗ trợ bản cũ, điều kiện hỗ trợ từ xa, trách nhiệm nhà cung cấp và quy trình chấm dứt dịch vụ. Code/model không rõ quyền phân phối phải được làm rõ hoặc thay thế trước đóng gói.
