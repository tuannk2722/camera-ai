# M1 · Phiên quan sát có thời hạn qua CLI cục bộ

Phạm vi đầu của SES-01 / AC-07 là cho người vận hành bật một phiên có hạn, đóng terminal, rồi xem hoặc dừng phiên trên cùng máy. Gateway giữ thời hạn. Dữ liệu thử là video tổng hợp `fixture://entry-synthetic` của camera `example-entry`. Các quy tắc về phiên và thời gian lấy từ [DOMAIN](../../spec/DOMAIN.md) và [ma trận nghiệm thu](../../spec/VERIFICATION.md).

## Thao tác của người vận hành

| Lệnh sau `python -m camera_ai` | Kết quả quan sát được |
|---|---|
| `session-start --duration-s 30 --key demo-session-001` | Gateway xác nhận đọc được một frame tổng hợp, rồi cấp ID, thời điểm bắt đầu và thời điểm hết hạn UTC. Phiên có mục đích `OBSERVE`, xử lý `LOCAL` và ý định `TIMED`. |
| `session-status <id>` | Trả trạng thái của chính phiên đó. Sau khi hết giờ, trạng thái là `STOPPED` với lý do `DURATION_REACHED`. |
| `session-stop <id>` | Đánh dấu phiên đã dừng với lý do `OPERATOR_STOPPED`. Gọi lại trả kết quả cuối, kể cả khi camera đã có phiên mới. |

Lát cắt này kiểm vòng đời phiên. Frame đầu là bằng chứng nguồn sẵn sàng lúc bắt đầu. Trạng thái phiên độc lập với sức khỏe của decoder và kết quả AI. Dữ liệu lưu gồm định danh, thời gian và lý do chuyển trạng thái. Kiểm nhận diện người quen, gửi tin và gọi thiết bị thuộc các lát cắt sau.

## Giao diện và quyền

CLI dùng listener quản trị loopback của gateway, bearer token do operator cấp và cùng quy tắc chặn request có Origin như probe M0. Thao tác tạo, xem và dừng dùng lần lượt `POST /admin/v1/cameras/{camera_key}/sessions`, `GET /admin/v1/sessions/{id}` và `POST /admin/v1/sessions/{id}/stop`. Khi triển khai, hợp đồng OpenAPI quản trị ghi request, response, quyền, lỗi và ví dụ. Giao diện web cho PWA trong [INTERFACES](../../spec/INTERFACES.md) có listener và cơ chế xác thực riêng.

Thời lượng thử từ 1 đến 1800 giây. Gateway ấn định deadline một lần khi chấp nhận phiên. Tạo thành công trả 201. Retry cùng khóa và tham số trả lại cùng phiên và deadline. Cùng khóa nhưng đổi tham số, hoặc yêu cầu một phiên thứ hai khi camera đang có phiên, trả 409. ID chưa biết trả 404. Khi nguồn thử thiếu hoặc không giải mã được, lệnh báo lý do và camera còn có thể nhận yêu cầu bắt đầu mới. Trong lúc kiểm nguồn, STOP của một phiên đã tồn tại phải tiếp tục được xử lý.

## Thời hạn và khôi phục

Gateway sở hữu trạng thái và định giờ bằng đồng hồ monotonic. Trước khi cho phép bắt đầu, trả trạng thái hoặc ghi STOP, gateway đối chiếu deadline. Tại đúng hạn, lý do hết giờ có hiệu lực kể cả khi callback bộ định giờ đến trễ. Dùng lại bộ đọc nếu một probe đang đọc cùng nguồn, rồi giải phóng lượt đọc kiểm nguồn sau frame đầu.

Trong thư mục `--state-dir`, thêm SQLite `sessions.sqlite3` với schema có phiên bản. Khóa retry, bản ghi phiên và audit thay đổi trong cùng giao dịch. Mỗi camera có tối đa một phiên đang chạy. Audit ghi ID phiên, camera, actor, hành động, lý do và thời gian UTC. Khi gateway khởi động lại, nó kết thúc các phiên còn đánh dấu đang chạy với lý do `GATEWAY_RESTARTED` trước khi nhận lệnh. Retry sau khởi động trả về phiên cũ đã kết thúc.

## Điều kiện nghiệm thu vòng này

- Chạy CLI trong tiến trình riêng, kiểm tạo, đọc từ terminal khác, dừng sớm và tự hết giờ. Đọc lại cùng khóa sau khi kết thúc.
- Kiểm hai lệnh start đồng thời, retry khác tham số, STOP lặp cho ID cũ sau khi phiên mới đã bắt đầu, nguồn lỗi và token sai.
- Kiểm mốc ngay trước và đúng deadline, worker chờ dữ liệu và khởi động lại gateway với cùng thư mục trạng thái. Đối chiếu ID, actor, lý do và thời điểm trong SQLite.
- Chạy lại kiểm đặc tả và bộ hồi quy M0 trên dữ liệu tổng hợp. HIL và nghiệm thu phiên từ điện thoại cần biên bản riêng.
