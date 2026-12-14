# Biên bản đối chiếu sơ đồ — v2.0

Nguồn chính: [https://github.com/0melett3-2/online-food-ordering-system](https://github.com/0melett3-2/online-food-ordering-system/tree/0f9d822037e31a1540713d3143c1252e86bfcb89), commit **0f9d822037e31a1540713d3143c1252e86bfcb89**.

## Kết luận kiểm tra

Đã đối chiếu toàn bộ 18 nhóm gốc, tạo 25 hình logic. Mã ứng dụng, monitoring và Compose khớp byte với source ZIP đã cung cấp. ERD khớp 71 cột thuộc 10 bảng; state machine có 6 cạnh Order, 5 cạnh Payment và 3 cạnh Shipment. Sequence được đọc đối chiếu với router, service, client và các test liên quan; đã phản biện chéo những nhánh dễ sai về commit, retry, expired và background task.

Đây là **kiểm tra tĩnh tính nhất quán sơ đồ–mã nguồn**. Không chạy mới pytest, Docker, ngrok hoặc Stripe, và không dùng kết quả này để tuyên bố production-ready hay mọi cuộc đua đều đã được kiểm chứng.

## Kiểm tra tệp

Kết quả cuối của render/PNG/SVG/PDF, nguồn JSON và tính bảo toàn thông điệp qua các trang được ghi ở `validation.json`. Hash mỗi nguồn code được lưu trong `source-manifest.json`. Tất cả hình được render và xem để tìm chữ bị cắt, mũi tên đè nhãn hoặc connector gây hiểu nhầm.

## Phạm vi kỹ thuật

- Public route dùng JWT tại Gateway, identity headers ở service. Gateway bỏ internal key do client gửi, không tự gắn key đó cho public router.
- Nội bộ domain service dùng X-Internal-Key, không qua Gateway. Source chỉ có mô hình dữ liệu riêng từng service, không FK xuyên DB.
- Luồng bình thường và các nhánh lỗi trọng yếu được mô tả; các hình không thay thế code hoặc đặc tả mọi interleaving đồng thời.
- Report-pages chỉ chia cách trình bày. Toàn bộ message/note/ref và guard nguồn được bảo toàn, không thêm nghiệp vụ mới.

## Đối chiếu chi tiết


### Kiến trúc và quyền


**Mã nguồn:** GitHub `0melett3-2/online-food-ordering-system`, commit `0f9d822037e31a1540713d3143c1252e86bfcb89`.

Đã đọc trực tiếp các file liên quan; không sửa mã ứng dụng. Bản sửa áp dụng cho cấu trúc và hành vi có trong mã nguồn này.

## 01 – Ca sử dụng và quyền theo vai trò

- Có actor `Guest`, `Customer`, `Admin`, `Stripe` và boundary hệ thống.
- Guest: đăng ký customer, đăng nhập, xem nhà hàng/thực đơn.
- Customer: tạo đơn; lấy lại/thử lại checkout; hủy đơn PENDING; xem đơn, payment và tracking thuộc mình.
- Admin: tạo/sửa/bật tắt nhà hàng/món; xem mọi đơn/payment/tracking; xem shipment và cập nhật trạng thái.
- Các ca đăng nhập, browse và hồ sơ riêng của Customer/Admin được ghi trong chú thích để bớt association chồng nhau. Không suy diễn Admin được tạo, hủy hay trả tiền hộ.
- Một ellipse có thể nhóm các thao tác cùng mục đích; đây là sơ đồ ca sử dụng tổng quan, không phải danh sách endpoint 1–1. Không thêm include/extend giả, không thêm chức năng xóa hay hoàn tiền.

Nguồn: `gateway/app/rules.py:32 (RULES)`; `services/order/app/routers/public.py:19,58,69 (require_role customer)`; `services/order/app/services/orders.py:get_order,list_orders,tracking`; `services/payment/app/services/payments.py:get_for_order`; `services/delivery/app/routers/public.py:15,27`; `services/restaurant/app/routers/public.py:52,61,71,81,91`; `services/auth/app/routers/public.py:16,22,29`.

## 02 + 02b – Kiến trúc và lời gọi nội bộ

02 thể hiện đường public: Client/Stripe → ngrok → Gateway → service đích; SDK Payment → Stripe đi trực tiếp. Mỗi service gắn đúng DB riêng. Mũi tên chỉ chiều khởi tạo request, không biểu diễn response. Route prefix trong ô service là nhóm API, vẫn tuân theo allowlist từng method/path.

02b là hình bổ sung cần giữ cạnh 02: năm mũi tên đánh số kèm bảng endpoint đầy đủ. Callback Payment → Order và Delivery → Order là request HTTP riêng, không phải phản hồi hai chiều của quote/tracking. Order → Payment gồm cả `current`. Auth không có HTTP call tham gia orchestration này. Mọi internal API dùng X-Internal-Key; Gateway không public các path này.

Nguồn: `gateway/app/proxy.py:31,44,78`; `gateway/app/routes.py:build_route_table,resolve`; `services/order/app/clients/restaurant.py:RestaurantClient`; `services/order/app/clients/payment.py:PaymentClient`; `services/order/app/clients/delivery.py:DeliveryClient`; `services/payment/app/clients/order.py:OrderClient`; `services/delivery/app/clients/order.py:OrderClient`; `services/payment/app/clients/stripe_gateway.py:StripeGateway`; `docker-compose.yml`.

Không đưa Prometheus vào 02 để tránh nối mười mấy đường vào một hình; monitoring được thể hiện ở 17 và chú thích ngay trong 02.

## 17 – Triển khai

- Thể hiện đủ 13 container mặc định: gateway + 5 domain services + 5 PostgreSQL + Prometheus/Grafana.
- Mô hình ngrok CLI chạy ở Windows như môi trường đã nghiệm thu; ngrok cloud là dịch vụ ngoài máy, không tính container.
- Compose profile public là **phương án thay thế** CLI: thêm ngrok container, tổng 14 container, forward trực tiếp `gateway:8000`.
- Mọi app container lắng nghe :8000; mapping host 127.0.0.1:8000…8005 được ghi riêng. PostgreSQL chỉ :5432 nội bộ, không publish host.
- 7 volumes: 5 database + 2 monitoring. Note volume và endpoint group không phải container.
- Grafana query Prometheus; Prometheus scrape trực tiếp 6 `/metrics`, chu kỳ 5s; chỉ target Gateway dùng Bearer METRICS_TOKEN trong cấu hình này.
- Arrow ngrok cloud → CLI thể hiện chiều chuyển tiếp request qua tunnel; không hàm ý cloud chủ động mở kết nối inbound qua firewall. Tunnel do agent duy trì, đã ghi rõ trên arrow.
- REST nội bộ lược bỏ khỏi deployment; xem 02b. Đây là deployment view dùng stereotype giải thích `device`, `executionEnvironment`, `container`, `process`; không khẳng định tuân thủ toàn bộ UML metamodel.

Nguồn: `docker-compose.yml:28–224 (services)`, `docker-compose.yml:226–242 (network, volumes, secrets)`; `monitoring/prometheus/prometheus.yml:1–31`; `monitoring/grafana/provisioning/datasources/prometheus.yml:8`.

## 18 – Thành phần

- Gateway có proxy.py dùng HTTPX AsyncClient, rules/security để allowlist/JWT; việc đặt lại identity headers thuộc proxy.py.
- Docs/OpenAPI là đường riêng: GET schema từ 5 service bằng HTTPX async, merge/filter, không đi qua business service như một bước xử lý nghiệp vụ.
- Public router nhận request Gateway; internal router nhận lời gọi service dùng X-Internal-Key. Gateway không gắn X-Internal-Key khi forward public API: `forward_headers` loại key do client gửi, gắn X-Request-ID và chỉ gắn X-User-Id/X-User-Role khi có identity. Các public dependency đọc danh tính từ hai header này; kiểm tra khóa nội bộ là đường riêng của internal router. Schema/deps là dependency hỗ trợ; không phải tất cả bước runtime tuyến tính.
- Business logic truy cập SQLAlchemy/own DB.
- REST client riêng dùng ServiceClient/HTTPX. StripeGateway riêng dùng StripeClient/RequestsClient → Stripe API. Không đặt Stripe dưới ServiceClient.
- Node StripeGateway chỉ áp dụng Payment; outbound REST chỉ Order/Payment/Delivery. Auth/Restaurant không có lời gọi nghiệp vụ outbound hiện tại, dù có file base.py theo template.
- Domain service là mẫu cấu trúc áp dụng tùy service, không khẳng định tất cả service đều có domain.py/Stripe adapter.
- Middleware/logging/metrics/error handlers được lược khỏi nhánh, có note phạm vi. Nét liền: gọi/sử dụng; nét đứt: hỗ trợ dependency. Thứ tự các hàng không biểu diễn thứ tự thời gian.

Nguồn: `gateway/app/main.py:create_app`, `gateway/app/proxy.py:forward_headers,authenticate,proxy`, `gateway/app/openapi_merge.py:merge_openapi`; `services/*/app/routers/{public,internal}.py`; `services/*/app/{schemas,deps,models,database}.py`; `services/order/app/clients/{restaurant,payment,delivery}.py`; `services/{payment,delivery}/app/clients/order.py`; `services/payment/app/clients/stripe_gateway.py:46 (StripeGateway)`, `services/*/app/clients/base.py:16 (ServiceClient)`.

## Kiểm tra trực quan

Các nguồn DOT đều render thành PNG bằng Graphviz không báo lỗi/cảnh báo; đã mở ảnh và sửa các caption bị đường nối đi qua. Không có chữ bị crop. Hình nhiều container nên ưu tiên SVG hoặc một trang riêng; không ép vào một nửa trang Word.

Không chạy lại runtime/ngrok/Stripe trong tác vụ sửa sơ đồ; các kết luận ở đây là kiểm tra tĩnh theo source commit.


### Dữ liệu và trạng thái


Nguồn đã đọc: repository `0melett3-2/online-food-ordering-system`,
commit `0f9d822037e31a1540713d3143c1252e86bfcb89`.
Các đường dẫn và số dòng dưới đây thuộc đúng commit này.
Không sửa mã ứng dụng hoặc chạy lại hệ thống nghiệp vụ trong tác vụ vẽ sơ đồ.

## Kết quả theo sơ đồ

| Hình | Căn cứ chính | Nội dung đã làm rõ |
|---|---|---|
| 03 | `services/auth/app/models.py:16` (`User`) | Đủ 6 cột, đúng kiểu PostgreSQL/nullability, PK/UQ và CHECK role. |
| 04 | `services/restaurant/app/models.py:18,29` (`Restaurant`, `MenuItem`) | Đủ 13 cột trong 2 bảng. FK nội bộ restaurant_id; price > 0; hai cờ Boolean có cả default ứng dụng và server default TRUE. FK không có ON DELETE CASCADE. |
| 05 | `services/order/app/models.py:16,44`; `services/order/app/migrations.py:5`; `services/order/app/schemas.py:39` | Đủ 18 cột. current_payment_id nullable. REF tách FK. Cột snapshot item_name/unit_price đúng. FK order_id cascade. DB cardinality 0..* khác quy tắc API 1–20 dòng không trùng món. |
| 06 | `services/payment/app/models.py:16,47,64`; `services/payment/app/migrations.py:5` | Đủ 21 cột/3 node bảng độc lập. stripe_create_params là TEXT, không phải JSONB. UQ stripe_session_id nullable; UQ stripe_event_id; partial unique index chỉ PENDING theo order_id. Cạnh FK chỉ nối payments với payment_events. payment_cancellations không có cạnh và không liên kết bằng FK với payments. PK của bảng này không tự tăng. |
| 07 | `services/delivery/app/models.py:16,37`; `services/delivery/app/services/shipments.py:20` | Đủ 13 cột/2 bảng. UNIQUE order_id nghĩa là tối đa một shipment/đơn. FK shipment_id cascade. 0..* sự kiện ở DB, sự kiện CREATED được bảo đảm bởi ứng dụng. |
| 14 | `services/order/app/domain.py:15`; `services/order/app/services/orders.py:183,205,231,276` | Giữ đúng 6 cạnh chuyển trạng thái được phép. Ghi rõ hai đường bù trong cùng transaction. Không vẽ trạng thái nghiệp vụ cuối bằng ký hiệu final có tên. Không mở lại CANCELLED hoặc COMPLETED. |
| 15 | `services/payment/app/services/payments.py:101,177,225,279`; `services/payment/app/domain.py:5` | Một hình mô tả một attempt. SUCCEEDED đến muộn được ghi nhận từ FAILED/CANCELLED; không có FAILED → PENDING trên cùng hàng. Retry mới tạo attempt mới. FAILED ghi nhãn Phiên hết hạn; guard unpaid chỉ gắn nhánh đối soát /pay. Chỉ thấy Stripe paid khi retrieve chưa đủ để tự chuyển SUCCEEDED; webhook hợp lệ mới chốt. |
| 16 | `services/delivery/app/domain.py:5,13,18`; `services/delivery/app/services/shipments.py:67` | Chỉ 3 bước tiến. DELIVERED là trạng thái nghiệp vụ có xử lý nội bộ để đồng bộ lại, không phải UML final. Gửi lại DELIVERING/DELIVERED không thêm event; callback sau commit có order_sync FAILED vẫn giữ trạng thái. order_sync OK là HTTP 200, có thể ignored; Order chỉ chuyển nếu trạng thái của đơn cho phép. |

## Kiểm chứng đã thực hiện

- Đọc trực tiếp models, migrations, schemas và logic trạng thái của ba service.
- Đọc các test đã tồn tại để đối chiếu ý định nghiệp vụ: `services/order/tests/test_domain.py`; các nhánh callback cũ, thành công sau mất response trong `test_reliability.py`; hủy/đồng bộ bù trong `test_payment_flow.py`; late paid, expired và cancellation trong `services/payment/tests/test_payments.py`; cancellation fence và unknown attempt trong `test_reliability.py`; toàn bộ chuyển trạng thái, lặp và callback lỗi trong `services/delivery/tests/test_shipments.py`.
- So sánh AST của models với các bảng HTML trong nguồn DOT: **71/71 cột của 10 bảng** khớp tên, kiểu, nullability, PK/FK/UQ/IDX.
- Đối chiếu tự động các cạnh của 3 sơ đồ trạng thái: Order 6 cạnh, Payment 5 cạnh và Shipment 3 cạnh; kết quả lưu ở `validation-data.json`.
- Render 8/8 DOT bằng Graphviz thành SVG và PNG thành công, không có lỗi/cảnh báo. Đã mở ảnh để kiểm tra bố cục và chữ.
- Đây là kiểm chứng sơ đồ theo mã nguồn, không phải kết quả chạy mới của pytest hoặc nghiệm thu runtime.

## Quy ước

- ERD là mô hình vật lý PostgreSQL hiện có, không vẽ database hợp nhất.
- PK/FK/UQ/IDX/REF và `?` giải thích trực tiếp trên từng hình.
- `REF` không tạo khóa ngoại xuyên database.
- `status` ở Order, Payment, Delivery không có CHECK enum trong models; các giá trị và chuyển trạng thái được kiểm soát tại ứng dụng.
- Timestamp dùng Python UTC defaults/onupdate; không gán nhầm thành server default/trigger.
- Mũi tên ở state là chuyển trạng thái nghiệp vụ. Hành vi đồng bộ lại được ghi trong compartment của Shipment để tránh hiểu thành một chuyển trạng thái tự lặp.
- Khuyến nghị dùng SVG khi chèn báo cáo; ERD Order/Payment nhiều trường nên dành một trang riêng đủ rộng.



### Các luồng tuần tự


Mốc mã nguồn: `0f9d822037e31a1540713d3143c1252e86bfcb89` trong repository `0melett3-2/online-food-ordering-system`. Đối chiếu tĩnh trực tiếp các hàm triển khai và các ca kiểm thử có sẵn; không chạy lại runtime hoặc Stripe trong công việc biên tập hình.

## Phạm vi và ký hiệu

- Tạo bảy hình: `08-seq-auth`, `11-seq-retry`, `11b-seq-expired-payment`, `12-seq-cancel`, `12b-seq-expire-fence`, `13-seq-delivery`, `13b-seq-tracking`.
- Mỗi hình từ ba đến bốn lifeline; đối tượng DB chỉ tách riêng ở hình Auth. Self-message `COMMIT` ở service biểu thị giao dịch của DB do service đó sở hữu, không phải distributed transaction.
- Gateway xuất hiện ở các thao tác công khai. API nội bộ gọi trực tiếp service, qua HTTP với `X-Internal-Key`, không đi qua Gateway. HTTP response dùng đường nét đứt; các hàm xử lý cục bộ là self-message.
- Các nhóm có tên `Chỉ ...` là phần tiếp tục có điều kiện. Nhánh ghi `dừng nhánh` không đi vào phần thành công. Chú thích lỗi chỉ rõ các phần sau đó không được thực hiện khi điều kiện lỗi xảy ra.
- Chia hình là để giữ cỡ chữ dùng được trong báo cáo; không thay đổi thứ tự nghiệp vụ. Các nhánh validation 422, token 401, role 403 và not-found 404 được ghi ở chú thích hoặc tài liệu, không lặp trên mọi lifeline.
- Hình 11 tham chiếu hình `09b-seq-checkout-session` cho quy trình Payment tạo/dùng lại session; đây là cùng quy trình `create_payment` mà tạo đơn và thanh toán lại đều dùng.

## Hình 08 — Auth

`services/auth/app/routers/public.py:login,me`, `services/auth/app/services/users.py:authenticate`, `services/auth/app/security.py:verify_password,create_access_token`, `gateway/app/proxy.py:authenticate,forward_headers`, `gateway/app/security.py:decode_token`.

- Login hợp lệ mới cấp JWT. Bcrypt dùng hash của user; email không tồn tại dùng dummy hash. Lỗi credentials trả cùng `401 INVALID_CREDENTIALS`.
- Gateway chỉ chấp nhận HS256, bắt buộc exp/sub/role; kiểm tra sub là chuỗi số và role hợp lệ. Gateway tự xác minh, không gọi lại `/auth/me` trên mọi yêu cầu.
- Gateway bỏ `Authorization`, `X-User-Id`, `X-User-Role`, `X-Internal-Key` do client gửi; gắn lại X-User-Id/Role từ JWT. Header request-id được xử lý riêng và lược bớt trên sơ đồ.
- `/auth/me` truy vấn user theo id; user không còn tồn tại trả 401. `UserOut` không chứa hash. Nhánh GET /me mô tả lần gọi tiếp theo sau login thành công, không phải tự động thực hiện sau login thất bại.
- Các test liên quan: `test_login_returns_valid_jwt`, `test_login_failures_are_indistinguishable`, các test forged headers và invalid claims của Gateway.

## Hình 11 — Retry Checkout

`services/order/app/routers/public.py:pay_order`, `services/order/app/services/orders.py:pay_order,_lock_owned_order`, `services/order/app/clients/payment.py:PaymentClient.create`, `services/payment/app/services/payments.py:create_payment,_materialize`.

- Chỉ customer sở hữu đơn; khóa dòng trước kiểm tra và gọi Payment. Đơn cho phép PENDING hoặc PAYMENT_FAILED. Callback/cancel khác được serialize bởi khóa này.
- Payment trả 200 khi dùng lại attempt, 201 khi tạo mới. Sau khi nhận session hợp lệ, Order lưu current_payment_id, chuyển PAYMENT_FAILED về PENDING (nếu cần), COMMIT rồi trả HTTP 200.
- Payment không tạo session mới chỉ vì local TTL hết. Session hiện hành open+unpaid+url dùng lại; expired+unpaid mới được đánh dấu FAILED và thay thế. Nếu chưa biết Stripe đã tạo thành công hay chưa, phục hồi bằng tham số+idempotency key đã lưu, không cấp key mới để bỏ qua sự bất định. Reservation quá 23 giờ chưa rõ kết quả bị chặn để đối soát. Hình chi tiết 09b chịu trách nhiệm minh họa các bước này.
- Payment đã SUCCEEDED, có cancellation fence hoặc dữ liệu amount/user không khớp gây 409. Order giữ 409. Những `AppError` khác từ Payment được Order chuyển thành 503 PAYMENT_UNAVAILABLE.
- Không có bước `FAILED → PENDING` trên cùng Payment attempt. Retry có thể tạo bản ghi Payment mới; Order là thực thể chuyển PAYMENT_FAILED → PENDING.

## Hình 11b — Expired webhook

`services/payment/app/services/payments.py:handle_webhook,current_payment_status`, `services/order/app/services/orders.py:apply_payment_status`, `services/payment/app/clients/order.py:OrderClient.report_payment`.

- Hình bắt đầu bằng signed expired webhook hợp lệ và payment đã xác định. Dedupe, unknown session và signature failures nằm ở hình 10, không ngầm coi mọi webhook đều hợp lệ.
- Expired chỉ đổi Payment PENDING → FAILED. SUCCEEDED/CANCELLED không bị expired kéo về FAILED.
- Payment đã SUCCEEDED mà nhận expired vẫn báo SUCCEEDED cho Order vì điều kiện `notify` dùng trạng thái Payment sau xử lý, không chỉ dựa loại webhook. Hình có nhánh riêng; không gộp trường hợp này vào nhánh không callback. CANCELLED không callback; FAILED không phải latest cũng không callback.
- Chỉ thông báo FAILED nếu payment đó là latest attempt. Payment commit state/event trước callback, giải phóng advisory lock. Order có thể gọi lại GET `/internal/payments/{order_id}/current` mà không tạo vòng giữ khóa Payment→Order→Payment.
- Order bỏ qua FAILED khi không còn PENDING/PAYMENT_FAILED hoặc payment_id cũ hơn current_payment_id. Nếu còn ứng viên, gọi /current và chỉ áp dụng khi cả id và status=FAILED khớp. Không khớp thì ignored.
- Event được marked processed=true chỉ sau callback thành công hoặc không cần callback. Callback cần thiết thất bại (gồm /current bị lỗi khiến Order không ACK) trả 500, processed vẫn false; webhook gửi lại còn xử lý được.
- Các test liên quan: `services/order/tests/test_reliability.py` kiểm tra stale failure, lost create response và /current unavailable; `services/payment/tests/test_reliability.py:test_old_failed_callback_retry_not_forwarded_after_new_attempt`.

## Hình 12 và 12b — Cancel

`services/order/app/services/orders.py:cancel_order`, `services/order/app/clients/payment.py:PaymentClient.expire`, `services/payment/app/services/payments.py:expire_for_order,_materialize,_check_legacy_history`, `services/payment/app/models.py:PaymentCancellation`.

- Order giữ khóa dòng, chỉ customer chủ đơn và status PENDING. Không hủy Order trước khi Payment trả kết quả thành công.
- Payment acquire advisory lock theo order_id. Payment SUCCEEDED trả 409; dấu hủy đã tồn tại trả 200 nothing_to_expire; dữ liệu legacy phải được kiểm tra Stripe trước xử lý tiếp.
- Không có payment PENDING vẫn INSERT cancellation fence và COMMIT. Không tạo payment giả để ghi dấu hủy. Fence dùng order_id và chặn create request đến muộn.
- Nếu có pending chưa có Stripe id, `_materialize` phục hồi cùng key+params đã lưu. Nếu đã paid: 409; nếu open/unpaid: expire; nếu expired/unpaid: có thể hoàn tất. Expire báo SessionNotOpen thì retrieve lại: paid vẫn 409; ngoài expired/unpaid bị chặn đối soát.
- Chỉ sau đóng phiên an toàn mới lưu Payment CANCELLED (nếu có pending) cùng fence. Sau phản hồi 200, Order mới chuyển CANCELLED và COMMIT.
- Network/unresolved/Stripe error không phải bằng chứng hủy thành công. Order không chuyển CANCELLED; PaymentClient có thể đưa lỗi 502 hoặc 503 ra ngoài, khác với `/pay` gói thành 503 PAYMENT_UNAVAILABLE.
- Nếu Payment đã commit fence nhưng mất response, Order vẫn chưa hủy; lần `/cancel` tiếp có thể kết thúc nhờ existing fence. Không tự đảm bảo atomic commit xuyên hai DB.
- Các test liên quan: `test_cancel_fence_blocks_delayed_create_even_if_no_payment_exists`, `test_cancel_recovers_uncertain_create_and_closes_it`, `test_cancel_when_customer_just_paid_is_409_and_order_kept`, `test_cancel_when_payment_down_does_not_cancel`.

## Hình 13 — Delivery status

`services/delivery/app/services/shipments.py:update_status`, `services/delivery/app/routers/public.py:update_shipment_status`, `services/delivery/app/clients/order.py:OrderClient.report_delivery`, `services/order/app/services/orders.py:apply_delivery_status`.

- Public PATCH `/shipments/{shipment_id}/status` đòi admin tại Gateway và Delivery. Delivery khóa shipment trước kiểm tra.
- Chuyển hợp lệ phải đúng bước CREATED→PICKING_UP→DELIVERING→DELIVERED. Chuyển mới lưu status và thêm event cùng giao dịch, commit trước callback Order.
- PICKING_UP trả order_sync=NOT_REQUIRED. DELIVERING/DELIVERED mới báo Order.
- Request lặp đúng trạng thái hiện tại DELIVERING/DELIVERED chỉ nhả khóa và báo lại, không thêm event, không cập nhật note cũ, không thực hiện chuyển trạng thái mới. Lặp CREATED/PICKING_UP, đi lùi hoặc nhảy bước trả 409. Giá trị không thuộc enum trả 422 ở schema.
- Callback nhận 200 updated hoặc ignored đều cho order_sync=OK. `OK` chỉ có nghĩa đã nhận được 200, không đồng nghĩa bắt buộc đổi trạng thái Order.
- Hết lượt callback vẫn thất bại: API Delivery vẫn 200 với order_sync=FAILED và shipment đã lưu. Gửi lại đúng current DELIVERING/DELIVERED có thể sửa đồng bộ.
- Order DELIVERED khi còn PAID thực hiện lần lượt PAID→DELIVERING→COMPLETED trong một transaction; không thêm trạng thái giả, không hồi quy.
- Các test liên quan: `test_full_flow_notifies_order_only_for_delivering_and_delivered`, `test_order_sync_failure_keeps_status_and_resend_retries`, `test_going_backwards_or_past_the_end_is_conflict`.

## Hình 13b — Tracking

`services/order/app/services/orders.py:tracking,get_order`, `services/order/app/clients/delivery.py:DeliveryClient.get_shipment,create_shipment`, `services/delivery/app/services/shipments.py:create_shipment`.

- Customer chỉ đọc đơn sở hữu, admin đọc mọi đơn. Order kiểm tra ownership; Gateway chỉ xác minh JWT ở route tracking. Không phải chủ đơn trả 404 không tiết lộ tồn tại đơn.
- Trạng thái khác PAID/DELIVERING/COMPLETED trả TrackingOut shipment=null, không gọi Delivery.
- Delivery get trả 404 được chuyển thành None. Các lỗi khác được propagate (ví dụ Delivery không phản hồi), không phải đều trả null.
- Chỉ khi PAID mà chưa có shipment, Order thử tạo bù. Delivery idempotent order_id, tạo CREATED và event lần đầu; concurrent create được UNIQUE(order_id) chặn trùng. Đã có trả 200 bản cũ, mới trả 201.
- Tạo bù lỗi AppError được ghi log rồi trả tracking với shipment=null. Khi Order đã DELIVERING/COMPLETED mà missing shipment, code không tự tạo mới.
- Các test liên quan: `test_shipment_failure_keeps_order_paid_and_tracking_self_heals`, `test_tracking_before_payment_has_no_shipment`, `test_tracking_permissions_and_delivery_down`, `test_create_shipment_is_idempotent`.

## Rà soát chéo hình 09–10 của nhóm dựng hình

Đã đọc và kiểm tra `09-seq-create-order`, `09b-seq-checkout-session`, `10-seq-payment-webhook`, `10b-seq-create-shipment`, `10c-seq-webhook-retry` so với mã nguồn. Các thứ tự reservation commit trước gọi Stripe, commit Payment trước callback, Order commit PAID trước đăng ký task, task chạy sau gửi response, và marking event processed sau callback được biểu diễn đúng với phạm vi nhánh minh họa.

Các chỉnh sửa cụ thể:

1. Hình 09: Gateway xác minh JWT; kiểm tra role `customer` ở Order. Gateway rule của POST /orders là AUTHENTICATED, không phải CUSTOMER. Sửa nhãn để không quy sai trách nhiệm.
2. Hình 09: thống nhất đường dẫn retry theo placeholder `{order_id}`.
3. Hình 10: Order COMMIT khi chuyển PAID; nhánh ignored của `apply_payment_status` dùng ROLLBACK. Không mô tả COMMIT chung cho cả hai.
4. Hình 10: điều kiện lỗi là Payment không nhận 200 sau các lần thử, không khẳng định Order chắc chắn chưa nhận callback. Mất response có thể xảy ra sau Order đã commit.
5. Hình 10b: payload POST /internal/shipments là `order_id, address`; `delivery_address` là thuộc tính Order, được ánh xạ thành `address` bởi DeliveryClient.

Hình 09b đang minh họa nhánh tạo mới bình thường và lỗi SDK, không khai triển mọi trạng thái Stripe bất thường. Hình 10b minh họa tạo mới không có cuộc đua; khi có concurrent INSERT cùng order_id, code bắt IntegrityError và trả lại shipment hiện có với HTTP 200. Các giới hạn này không thay đổi ý nghĩa chính; tránh dùng hình để tuyên bố exactly-once hoặc distributed transaction.

