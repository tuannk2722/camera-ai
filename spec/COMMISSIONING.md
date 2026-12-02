# Hiệu chỉnh, đề xuất cấu hình và nghiệm thu tại một nhà

**Mục đích:** trả lời cho một vị trí và một mức tải: hệ thống thực sự thấy được ai, mất bao lâu để báo, có thể chạy local hay cần cloud, và điều kiện nào chỉ đủ để quan sát. Dữ liệu đầu vào gồm lựa chọn chủ nhà, profile từng camera, máy gateway, mạng, vùng, gallery đã được phép dùng, clip/lượt có nhãn và trạng thái trial nếu xét cloud.

## 1. Quy trình trình lắp phải hỗ trợ

| Bước | Thao tác | Bằng chứng ra |
|---|---|---|
| Khảo sát | Chốt vùng và mục tiêu, số nguồn dự kiến, yêu cầu ngày/đêm, chính sách theo nhóm, chi phí 0, lịch, người nhận, lưu gì trong bao lâu, quyền chuyển dữ liệu. | Phiếu nhu cầu theo site/camera, mức bao phủ tối thiểu chủ nhà chấp nhận và điều kiện cấm còi. |
| Xác minh nguồn | Thử URI được cấp hoặc ONVIF theo khả năng. Thử chính/phụ, codec, UDP/TCP, app hãng xem cùng, reboot và đổi IP. Với đầu ghi xác nhận đúng kênh vật lý. | Một hồ sơ cho mỗi khả năng. Ghi FPS nhận, lỗi, frame đầu, tuổi ảnh và thời gian reconnect. M0 hỗ trợ [probe nguồn](openapi.m0.yaml). |
| Khảo sát cảnh | Vẽ vùng và mask; đi tự nhiên theo các hướng, người gần/xa, nhanh/chậm, quay lưng, mũ, IR/ngược sáng, đi nhóm. Khởi đầu 5–10 lượt mỗi điều kiện có thể thu. | Người đối chứng đếm cả lượt detector bỏ sót; đo kích thước mặt, số frame hữu dụng và thời gian còn ở vùng. Cảnh thiếu mặt đề xuất chỉnh camera/ánh sáng trước. |
| Chỉnh thử | Chia enrollment, development và holdout theo lượt/phiên/ngày; có nhiều người thật và khách chưa đăng ký. Dùng dev để chỉnh, lặp cùng clip ở tốc độ thật và so các ứng viên trên đầu vào tương đương. | Manifests có ID, phiên bản, số lượt và nhãn theo từng người; ảnh/nhãn cá nhân giữ riêng. Clip của cùng một lượt không được nằm ở cả hai tập. |
| Đóng băng, đánh giá | Khóa profile, ngưỡng, gallery, model/preprocess, vùng và tiêu chí **trước** khi mở holdout. Thử tải tối đa cần bàn giao, viewer, ghi hình, Wi-Fi bận, cloud lạnh/ấm và điện thoại khóa. | Tách kết quả replay khỏi kết quả live. Ghi số đếm, mẫu số, p95, lỗi nghiêm trọng và mức tải thực. Chỉnh sau khi xem holdout phải lấy holdout mới. |
| Duyệt và bàn giao | Cho chủ nhà xem phương án, lý do phương án kế tiếp kém hơn, phạm vi hạn chế, hành vi lúc mất cloud và lựa chọn apply/rollback. Thử vài lượt quan sát rồi thử kênh/thiết bị thật do chủ nhà chọn. | Report bất biến + approval riêng + revision áp dụng. Có thể chấp nhận “chỉ thấy người về đêm”. Một báo cáo schema hợp lệ hoặc probe thành công chưa cấp quyền tự động. |

Lệnh điều khiển vật lý trong commissioning là bài test có người quan sát, bật riêng. Các phép so thuật toán, replay và OBSERVE chỉ ghi “sẽ gửi/sẽ hú”. Nếu nhà chưa thu đủ dữ liệu, giao preview/quan sát và hiển thị cụ thể điều kiện còn thiếu.

## 2. Ứng viên kỹ thuật và công suất

| Ứng viên | Tác vụ ở nhà | Tác vụ ở cloud | Lỗi phải kiểm |
|---|---|---|---|
| `LOCAL` | Decode, detector người, face/alignment/embedding, matcher, policy và lưu trữ | Không | Máy nóng, tăng tải nhiều nguồn, tranh CPU với preview/ghi, decoder treo. |
| `CROP_CLOUD` | Decode, detector/track, mask/crop ảnh gốc, matching, policy | Face/embedding trên crop | Bỏ sót người local, crop mất đầu, trễ mạng, kết quả về sai thứ tự, crop nhiều người làm tăng byte. |
| `FRAME_CLOUD` | Decode, mask, lấy mẫu frame, tracking theo kết quả, matching, policy | Detector + face/embedding | Uplink cả lúc sân trống, cold start khi khách đến, quá ít frame cho đủ phiếu, timeout và hết quota. |

**Thứ tự tối ưu.** Bắt đầu với YOLO11n 416 ở Yoosee. Nếu mất box người, mới so 640, crop vùng cổng, cadence, confidence/NMS hoặc model cỡ khác. Nếu box tốt nhưng mặt kém, kiểm ảnh gốc và transform, motion blur, lỗi ghép track, alignment, top-1/top-2 và chất lượng gallery. Nếu inference chậm, thử số thread/runtime (ví dụ OpenVINO trên Intel), batching nhỏ có giới hạn chờ; xác nhận thực sự chạy trên backend được ghi. Khi export/quantize phải đo lại kết quả, calibration INT8 dùng dữ liệu tách khỏi holdout. Chỉ fine-tune detector sau khi có loại lỗi lặp lại, ground truth có quyền dùng và tập kiểm riêng. Model ứng viên chạy quan sát trên replay trước khi phát hành. [Ultralytics Benchmark](https://docs.ultralytics.com/modes/benchmark) · [OpenCV Face Detection and Recognition](https://docs.opencv.org/4.x/d0/dd4/tutorial_dnn_face.html)

**Ba phép thử công suất độc lập, rồi thử kết hợp:**

1. Tăng số người và số mẫu gallery. Vector giả đo được CPU/RAM; muốn công bố nhận đúng ở quy mô đó cần người thật, nhiều danh tính và khách âm tính độc lập. Ở gallery chỉ có một người thì đối chứng khách thành phần càng quan trọng. Có thể thêm người vượt số đã đo; báo mức cũ đã kiểm và chuyển phần tự động có liên quan sang chờ tái kiểm.
2. Tăng số người đồng thời trước một camera. Kiểm số track giữ đúng, số người có phiếu trước khi rời vùng, thời gian chờ lâu nhất, ca che nhau và nhận người quen muộn. Hai phép embedding mỗi frame chỉ là một ngân sách tính toán. Số người có thể nhận qua nhiều frame phụ thuộc thời gian họ còn trong hình.
3. Bật đồng thời các camera, nhiều người, viewer và chế độ lưu giống bàn giao. Đo camera xấu nhất và tài nguyên tổng, thử một nguồn hỏng. Công bố **tổ hợp** đã kiểm cùng điều kiện ngày/đêm, kích thước gallery, model, chế độ compute và thời gian chạy. Không ghép các giá trị tối đa của ba thí nghiệm khác nhau.

## 3. Chỉ số và quy tắc chọn

Đơn vị mẫu là **một người trong một lượt**, người chấm theo clip tham chiếu độc lập. Đăng ký danh tính trong thư viện và nhãn bối cảnh đi cùng là hai trường khác nhau. “Đủ mặt” ở mẫu số đánh giá do quy tắc ground truth đã khóa (khả năng nhìn rõ, kích thước, số frame/span), đánh dấu độc lập với output của detector được chấm để tránh chỉ tự đếm những gì nó đã thấy.

| Chỉ số | Mẫu số/nguồn | Gate tham khảo cho pilot gia đình |
|---|---|---|
| Coverage | Lượt đủ mặt / **tất cả** lượt xuất hiện, gồm lượt detector bỏ sót | Công bố theo vùng/ngày/đêm. Mức cần để kích hoạt tự động do site duyệt trước thử. |
| Đúng người quen | Số gọi đúng tên / lượt quen đủ mặt; báo thêm đúng tên / **toàn bộ** lượt quen | Mục tiêu ≥90% trên lượt đủ mặt. Báo riêng sai sang tên khác, thành khách và chưa rõ. |
| Không nhận khách nhầm thành người nhà | Lượt khách gán KNOWN / mọi lượt khách thật ngoài gallery | Mục tiêu pilot 0 ca quan sát; báo số tuyệt đối. 0/30 lượt độc lập vẫn có cận trên một phía 95% xấp xỉ 9,5%. |
| Phát hiện khách đi riêng | Số lượt đơn đúng có event / lượt khách đi riêng đủ mặt, và kết quả trên toàn bộ lượt đơn | Mục tiêu ≥90% trong phạm vi đủ mặt; một lượt sinh một event, kiểm riêng delivery tới điện thoại. |
| Còi sai theo policy | Số lượt sẽ hú/đã hú trái quy tắc; đếm số lượt miễn/cần hoãn có mặt trong tập | 0 ca vi phạm; phải có khách đi cùng, chưa rõ, track chồng, quá tải, lượt đã rời vùng và STOP. Kiểm mô phỏng và HIL nếu công bố có còi. |
| Độ trễ | UTC/monotonic đúng nguồn: frame mặt đủ rõ đầu tiên → inference → đủ phiếu → event commit → provider nhận → **điện thoại hiển thị** | Mục tiêu p95 ≤5 s lúc online, khai báo số mẫu. Ghi cả missed/tin không đến; p95 chỉ trên mẫu thật sự hiển thị. Ghi riêng cold start, không dùng timestamp provider thay số đo hiển thị. |
| Năng lực hệ thống | FPS nhận/AI/drop, tuổi frame p95/max, thời gian phục hồi, RAM/CPU/VRAM, dung lượng, byte/request và lượng credit theo phiên | Đo 30 phút ở tải pilot, rút mạng rồi cấp lại. Nếu bàn giao 24/7 thì kiểm qua ít nhất một vòng sáng/tối và ghi thời gian ổn định. Mục tiêu tài nguyên/phục hồi gắn với máy và cấu hình đã thống nhất. |

Khởi đầu tập nghiệm thu khoảng 30 lượt quen và 30 lượt khách, thêm nhiều nhóm và điều kiện hiếm. Người lắp chốt số mẫu tối thiểu và mục tiêu từng điều kiện trước khi chạy. Mẫu số 0 hoặc thiếu lớp phải trả **chưa đo**; số ít không đủ cam kết phổ quát. Nếu phát hiện lẫn người thì truy ngược đúng tầng lỗi qua reason; cấm dùng lại bộ holdout đã xem làm đánh giá độc lập sau điều chỉnh. Bài toán nhận diện gallery là 1:N; chỉ số benchmark công bố trên bộ ảnh ngoài không thay phép đo tại nhà. [NIST FRTE 1:N Identification](https://pages.nist.gov/frvt/html/frvt1N.html)

**Thuật toán đề xuất có thể tái lập:**

1. Khóa yêu cầu site, phạm vi dữ liệu, điều kiện chi phí thực trả 0, ngưỡng chất lượng, hạn độ trễ, dung sai khi so coverage/trễ và tổ hợp muốn hỗ trợ. Thử ban đầu 1–2 ứng viên mỗi nhánh để giảm công lắp. Ghi lại mọi ứng viên bị loại sớm cùng lý do.
2. Với mỗi ứng viên trong cùng scope và ground truth, loại ứng viên vi phạm quyền riêng tư/chi phí, kích còi cấm, khách→quen, năng lực hoặc các mục tiêu đã khóa. Có bằng chứng vi phạm thì FAIL; thiếu bằng chứng bắt buộc thì UNMEASURED. Không hạ ngưỡng giữa bài thử.
3. Trong các ứng viên PASS, xếp trước ứng viên có tỷ lệ `correct_identity_policy_all / all_visits` cao hơn. Tử số đếm lượt gọi đúng tên người quen hoặc xác nhận đúng khách và áp đúng chính sách theo nhóm. Lượt thiếu mặt/UNRESOLVED vẫn ở mẫu số và không tăng tử số. Báo riêng độ an toàn của quyết định giữ im lặng. Với các ứng viên trong biên dung sai so với tỷ lệ tốt nhất, lấy nhóm có p95 thấp nhất trong biên độ trễ đã chốt. Loại cấu hình thiếu dư địa tài nguyên đã cam kết. Nếu còn hòa thì ưu tiên LOCAL, tiếp theo ít byte rời nhà, cuối cùng ID theo thứ tự từ điển tăng dần. Các dải dung sai được khóa trước khi đọc kết quả.
4. `SELECT` chỉ khi có ứng viên đạt tại nhà trên tập HOLDOUT, có kiểm live và có bằng chứng phù hợp transport/feature. `MEASURE_MORE` cho thiếu dữ liệu; `OBSERVE_ONLY` khi đủ bằng chứng cho thấy chưa có cấu hình đạt ở scope đó. Báo riêng nếu một scope khác có thể bật (ví dụ ban ngày). Gợi ý chỉnh vị trí, ánh sáng, stream, cadence hoặc số camera đang hoạt động.
5. Người có quyền duyệt report, kiểm revision vẫn khớp rồi mới apply. Nếu apply lỗi, rollback revision cũ. Thay firmware/transport → đo lại nguồn; dời camera hoặc flip → đo vùng/ảnh; thay model/threshold/gallery → đánh giá lại phần danh tính liên quan; thay host, số luồng, vùng cloud hoặc chế độ ghi → đo tải/trễ liên quan. Không đánh dấu VERIFIED chỉ bằng sửa file cấu hình.

## 4. Report và ràng buộc liên trường

[JSON Schema](commissioning.schema.json) dùng JSON Schema Draft 2020-12; [ví dụ](commissioning.example.json) là dữ liệu giả để CI xác minh pipeline đọc báo cáo, có kết luận MEASURE_MORE. Một report dành cho một site và một điều kiện/nhóm camera có cùng scope kiểm. Muốn công bố cho nhiều điều kiện, lập report riêng hoặc tổng hợp tham chiếu đến các report đó. Tập số đếm bắt buộc là lõi so sánh; artifacts cục bộ trong `evidence_refs` giữ confusion matrix, số trên mọi lượt, ground truth, metrics per-camera, log tải và receipt kiểm điện thoại. Dashboard phải đọc được cả giá trị thiếu lẫn nguyên nhân.

Schema kiểm kiểu, số âm, trường bắt buộc và điều kiện lựa chọn cơ bản. Validator ngữ nghĩa của sản phẩm còn phải kiểm:

- Candidate ID duy nhất; `selected_id` phải trỏ tới một candidate PASS; min/max camera và tổng track phải tương thích với số camera. `SELECT` phải có evidence live/holdout người thật; trong cùng scope, phép so dùng chung phiên bản tập nhãn.
- Đối với chỉ số trên lượt đủ mặt: số đúng trên lượt đủ mặt ≤ số đủ mặt ≤ tổng lớp. Đối với chỉ số toàn bộ: số đúng toàn bộ ≤ tổng lớp, và không nhỏ hơn số đúng của tập con đủ mặt. Mọi lớp đều không thể vượt tổng lượt. Mẫu số 0 khi xuất tỷ lệ → null. Số quan sát hiển thị bằng 0 → p95 hiển thị null và ngược lại. Kết luận PASS cho cảnh báo cần đạt cả các ngưỡng và số mẫu đã chốt, gồm các ca bị cấm. Schema không thể chứng nhận phép đo ngoài đời.
- LOCAL không cần trial và byte gửi inference phải bằng 0. Ứng viên cloud không có bằng chứng trial còn hạn không được PASS. Nguồn tài liệu hoặc screenshot quảng cáo không thay bằng chứng cho tài khoản site; không lưu ảnh chứng từ chứa bí mật vào report công khai.
- Report chỉ append; approve/apply là hai thao tác riêng có actor cùng revision mong đợi. Rollback và thay gallery không được sửa ngược raw evidence.

## 5. Hạn mức và lựa chọn cloud trong giai đoạn thử

Trước mỗi phiên, kiểm bằng chứng loại tài khoản, nhà sở hữu, phạm vi dịch vụ, ngày hết hạn và chính sách tự dừng. Nếu nhà cung cấp không có API xác minh trường nào, màn hình thiết lập cho phép người có quyền ghi xác nhận từ console, thời điểm/hạn kiểm lại và điều kiện mất hiệu lực; khi không còn tin cậy phải dừng. Chỉ dùng dịch vụ trial có bảo đảm của nhà cung cấp ở phạm vi sử dụng đó. Budget alert hoặc trong tài khoản thanh toán có credit còn dư không đủ. Chủ nhà có thể cài local mà không có tài khoản cloud. Ưu tiên thí điểm Google Cloud Free Trial + Cloud Run CPU; Azure Free Account có spending limit là ứng viên thay thế. Giá, số credit, khu vực và eligibility phải kiểm lúc cài. [Google Free Trial](https://cloud.google.com/signup-faqs) · [Azure spending limit](https://learn.microsoft.com/en-us/azure/cost-management-billing/manage/spending-limit)

Giới hạn `deadline_session, max_requests, max_bytes, in_flight_limit` đặt ở gateway trước dispatch. Trần cloud và credential/quota tách theo nhà. Đo request thực, tải lên, xử lý, cold start, lưu container, log và egress nếu có. Ví dụ tính tải: 30 phút × 2 frame/s × 80 kB = 288 MB. Gửi crop/ảnh 10% thời gian với cùng kích thước trung bình còn 28,8 MB; khi ba người cùng vào phải đo lại số crop. Chọn vùng bằng phép đo trên đường mạng của nhà. Khi hết trial, hành vi chuẩn là dừng, thử bằng provider giả hoặc quyền hết hạn trong môi trường test, không tiêu tiền thật chỉ để chứng minh nhánh lỗi.
