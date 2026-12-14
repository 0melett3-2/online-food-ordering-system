# Hướng dẫn dùng sơ đồ trong báo cáo — v2.0

**Nguồn:** [0f9d822037e31a1540713d3143c1252e86bfcb89](https://github.com/0melett3-2/online-food-ordering-system/tree/0f9d822037e31a1540713d3143c1252e86bfcb89). 25 hình thuộc 18 nhóm gốc; 44 trang hình cho báo cáo.

## Quy ước chung

- PK/FK/UQ/IDX/REF/? được giải thích ngay trên ERD. REF là tham chiếu logic, không có FK xuyên DB.
- Sequence: nét liền là lời gọi; nét đứt là phản hồi; COMMIT là giao dịch DB của service đang xử lý. Nhánh alt là lựa chọn theo điều kiện, không nối tất cả nhánh thành một luồng chạy.
- Các group có guard “Chỉ …” chỉ được thực hiện khi điều kiện đúng. Nhánh lỗi ghi dừng không đi vào COMMIT thành công.
- Bản chia trang giữ mọi message/note của nguồn; nhánh vượt trang lặp lại guard và ghi tiếp/còn tiếp. Một participant có thể không hoạt động trên một phần nhưng vẫn giữ lifeline để định vị.
- Sơ đồ trạng thái mô tả business state. Hành vi gửi lại trạng thái Shipment là xử lý nội bộ, không tạo một transition hoặc event mới.
- Cấu trúc và deployment dùng hình hộp, stereotype và mũi tên có chú giải. Đây là các view kỹ thuật của project, không tuyên bố kiểm chứng hình thức toàn bộ UML metamodel.

## Danh mục

| Hình | Nội dung | Trang để chèn Word |
|---|---|---|
| 01 | [Ca sử dụng và quyền theo vai trò](01-use-case.svg) | [1 phần](report-pages/01-use-case.svg) |
| 02 | [Điểm vào hệ thống và quyền sở hữu dữ liệu](02-architecture.svg) | [1 phần](report-pages/02-architecture.svg) |
| 02b | [Lời gọi REST nội bộ và callback](02b-internal-calls.svg) | [1 phần](report-pages/02b-internal-calls.svg) |
| 03 | [ERD Auth](03-erd-auth.svg) | [1 phần](report-pages/03-erd-auth.svg) |
| 04 | [ERD Restaurant](04-erd-restaurant.svg) | [1 phần](report-pages/04-erd-restaurant.svg) |
| 05 | [ERD Order](05-erd-order.svg) | [1 phần](report-pages/05-erd-order.svg) |
| 06 | [ERD Payment](06-erd-payment.svg) | [1 phần](report-pages/06-erd-payment.svg) |
| 07 | [ERD Delivery](07-erd-delivery.svg) | [1 phần](report-pages/07-erd-delivery.svg) |
| 08 | [Đăng nhập và xác thực JWT](08-seq-auth.svg) | [2 phần](report-pages/08-seq-auth-p01.svg) |
| 09 | [Tạo đơn và yêu cầu thanh toán](09-seq-create-order.svg) | [2 phần](report-pages/09-seq-create-order-p01.svg) |
| 09b | [Tạo Checkout Session mới](09b-seq-checkout-session.svg) | [2 phần](report-pages/09b-seq-checkout-session-p01.svg) |
| 10 | [Webhook thanh toán thành công](10-seq-payment-webhook.svg) | [3 phần](report-pages/10-seq-payment-webhook-p01.svg) |
| 10b | [Tạo shipment sau PAID](10b-seq-create-shipment.svg) | [2 phần](report-pages/10b-seq-create-shipment-p01.svg) |
| 10c | [Nhận lại hoặc bỏ qua webhook](10c-seq-webhook-retry.svg) | [2 phần](report-pages/10c-seq-webhook-retry-p01.svg) |
| 11 | [Thanh toán lại / lấy lại Checkout](11-seq-retry.svg) | [3 phần](report-pages/11-seq-retry-p01.svg) |
| 11b | [Webhook hết hạn và chống sự kiện cũ](11b-seq-expired-payment.svg) | [3 phần](report-pages/11b-seq-expired-payment-p01.svg) |
| 12 | [Hủy đơn PENDING](12-seq-cancel.svg) | [2 phần](report-pages/12-seq-cancel-p01.svg) |
| 12b | [Đóng Checkout và ghi dấu hủy](12b-seq-expire-fence.svg) | [3 phần](report-pages/12b-seq-expire-fence-p01.svg) |
| 13 | [Cập nhật / đồng bộ giao hàng](13-seq-delivery.svg) | [4 phần](report-pages/13-seq-delivery-p01.svg) |
| 13b | [Tracking và tạo bù shipment](13b-seq-tracking.svg) | [3 phần](report-pages/13b-seq-tracking-p01.svg) |
| 14 | [Trạng thái Order](14-state-order.svg) | [1 phần](report-pages/14-state-order.svg) |
| 15 | [Trạng thái một Payment attempt](15-state-payment.svg) | [1 phần](report-pages/15-state-payment.svg) |
| 16 | [Trạng thái Shipment và đồng bộ lại](16-state-shipment.svg) | [1 phần](report-pages/16-state-shipment.svg) |
| 17 | [Triển khai Docker Compose và ngrok](17-deployment.svg) | [1 phần](report-pages/17-deployment.svg) |
| 18 | [Thành phần phần mềm và phụ thuộc](18-component.svg) | [1 phần](report-pages/18-component.svg) |

## Chú thích và căn cứ từng hình

### 01 — Ca sử dụng và quyền theo vai trò

Guest, Customer, Admin và Stripe có vai trò riêng. Customer chỉ thao tác đơn của mình; Admin quản trị danh mục và Shipment. Một số association chung được ghi trong chú thích để giảm giao cắt.

**Hình đầy đủ:** [SVG](01-use-case.svg) · [PNG](01-use-case.png) · [PDF](01-use-case.pdf)

**Các phần để chèn báo cáo:** [Phần 1](report-pages/01-use-case.svg)

**Nguồn triển khai:**

- [gateway/app/rules.py](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/gateway/app/rules.py)
- [services/order/app/routers/public.py](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/order/app/routers/public.py)
- [services/restaurant/app/routers/public.py](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/restaurant/app/routers/public.py)
- [services/delivery/app/routers/public.py](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/delivery/app/routers/public.py)

### 02 — Điểm vào hệ thống và quyền sở hữu dữ liệu

Client và webhook đi qua ngrok/Gateway; Payment gọi Stripe SDK trực tiếp. Mỗi service sở hữu một PostgreSQL riêng. Các lời gọi nội bộ được tách sang hình 02b; monitoring ở hình 17.

**Hình đầy đủ:** [SVG](02-architecture.svg) · [PNG](02-architecture.png) · [PDF](02-architecture.pdf)

**Các phần để chèn báo cáo:** [Phần 1](report-pages/02-architecture.svg)

**Nguồn triển khai:**

- [docker-compose.yml](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/docker-compose.yml)
- [gateway/app/proxy.py](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/gateway/app/proxy.py)
- [gateway/app/routes.py](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/gateway/app/routes.py)

### 02b — Lời gọi REST nội bộ và callback

Order điều phối Restaurant, Payment, Delivery. Hai callback Payment → Order và Delivery → Order là các HTTP request mới. Mỗi nhóm mũi tên có endpoint đầy đủ, gồm cả API current của Payment.

**Hình đầy đủ:** [SVG](02b-internal-calls.svg) · [PNG](02b-internal-calls.png) · [PDF](02b-internal-calls.pdf)

**Các phần để chèn báo cáo:** [Phần 1](report-pages/02b-internal-calls.svg)

**Nguồn triển khai:**

- [services/order/app/clients/payment.py](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/order/app/clients/payment.py)
- [services/order/app/clients/delivery.py](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/order/app/clients/delivery.py)
- [services/order/app/clients/restaurant.py](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/order/app/clients/restaurant.py)
- [services/payment/app/clients/order.py](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/payment/app/clients/order.py)
- [services/delivery/app/clients/order.py](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/delivery/app/clients/order.py)

### 03 — ERD Auth

Bảng users có email unique, hash mật khẩu, role với CHECK customer/admin. Timestamp được đặt ở ứng dụng. Không thể tự đăng ký admin qua API.

**Hình đầy đủ:** [SVG](03-erd-auth.svg) · [PNG](03-erd-auth.png) · [PDF](03-erd-auth.pdf)

**Các phần để chèn báo cáo:** [Phần 1](report-pages/03-erd-auth.svg)

**Nguồn triển khai:**

- [services/auth/app/models.py](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/auth/app/models.py)

### 04 — ERD Restaurant

restaurants sở hữu menu_items bằng FK nội bộ. Giá là INTEGER > 0. is_active và is_available khác nhau; FK restaurant_id không có ON DELETE CASCADE.

**Hình đầy đủ:** [SVG](04-erd-restaurant.svg) · [PNG](04-erd-restaurant.png) · [PDF](04-erd-restaurant.pdf)

**Các phần để chèn báo cáo:** [Phần 1](report-pages/04-erd-restaurant.svg)

**Nguồn triển khai:**

- [services/restaurant/app/models.py](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/restaurant/app/models.py)

### 05 — ERD Order

Order lưu snapshot tên và giá món, cùng current_payment_id. Các ID thuộc Auth, Restaurant, Payment là REF, không phải FK xuyên database. 0..* là cardinality DB; API tạo đơn yêu cầu 1–20 dòng.

**Hình đầy đủ:** [SVG](05-erd-order.svg) · [PNG](05-erd-order.png) · [PDF](05-erd-order.pdf)

**Các phần để chèn báo cáo:** [Phần 1](report-pages/05-erd-order.svg)

**Nguồn triển khai:**

- [services/order/app/models.py](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/order/app/models.py)
- [services/order/app/migrations.py](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/order/app/migrations.py)
- [services/order/app/schemas.py](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/order/app/schemas.py)

### 06 — ERD Payment

Mỗi đơn có thể có nhiều payment attempt, nhưng partial unique index giới hạn tối đa một PENDING. payment_events có event ID unique. payment_cancellations độc lập, có thể tồn tại trước mọi payment.

**Hình đầy đủ:** [SVG](06-erd-payment.svg) · [PNG](06-erd-payment.png) · [PDF](06-erd-payment.pdf)

**Các phần để chèn báo cáo:** [Phần 1](report-pages/06-erd-payment.svg)

**Nguồn triển khai:**

- [services/payment/app/models.py](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/payment/app/models.py)
- [services/payment/app/migrations.py](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/payment/app/migrations.py)

### 07 — ERD Delivery

UNIQUE(order_id) cho phép tối đa một Shipment cho mỗi Order. ShipmentEvent tham chiếu Shipment bằng FK cascade. CREATED event được tạo cùng Shipment bởi ứng dụng.

**Hình đầy đủ:** [SVG](07-erd-delivery.svg) · [PNG](07-erd-delivery.png) · [PDF](07-erd-delivery.pdf)

**Các phần để chèn báo cáo:** [Phần 1](report-pages/07-erd-delivery.svg)

**Nguồn triển khai:**

- [services/delivery/app/models.py](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/delivery/app/models.py)
- [services/delivery/app/services/shipments.py](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/delivery/app/services/shipments.py)

### 08 — Đăng nhập và xác thực JWT

Auth kiểm tra bcrypt và cấp JWT HS256; Gateway tự xác minh JWT ở yêu cầu tiếp theo. Gateway loại bỏ header định danh từ client và gắn danh tính xác minh. Auth đọc user theo ID khi gọi /auth/me.

**Hình đầy đủ:** [SVG](08-seq-auth.svg) · [PNG](08-seq-auth.png) · [PDF](08-seq-auth.pdf)

**Các phần để chèn báo cáo:** [Phần 1](report-pages/08-seq-auth-p01.svg) · [Phần 2](report-pages/08-seq-auth-p02.svg)

**Nguồn triển khai:**

- [services/auth/app/routers/public.py:login,me](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/auth/app/routers/public.py)
- [services/auth/app/services/users.py:authenticate](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/auth/app/services/users.py)
- [services/auth/app/security.py:verify_password,create_access_token](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/auth/app/security.py)
- [gateway/app/proxy.py:authenticate,forward_headers](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/gateway/app/proxy.py)
- [gateway/app/security.py:decode_token](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/gateway/app/security.py)

### 09 — Tạo đơn và yêu cầu thanh toán

Giá lấy từ Restaurant; phí ship từ Delivery. Order commit PENDING và snapshot trước khi gọi Payment. Lỗi Payment sau commit giữ lại đơn và trả thông tin để customer thử /pay.

**Hình đầy đủ:** [SVG](09-seq-create-order.svg) · [PNG](09-seq-create-order.png) · [PDF](09-seq-create-order.pdf)

**Các phần để chèn báo cáo:** [Phần 1](report-pages/09-seq-create-order-p01.svg) · [Phần 2](report-pages/09-seq-create-order-p02.svg)

**Nguồn triển khai:**

- [services/order/app/routers/public.py:create_order](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/order/app/routers/public.py)
- [services/order/app/services/orders.py:create_order,_lock_order](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/order/app/services/orders.py)
- [services/payment/app/services/payments.py:create_payment](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/payment/app/services/payments.py)

### 09b — Tạo Checkout Session mới

Nhánh tạo mới lưu reservation, tham số Stripe và idempotency key trước tác động từ xa. Sau commit phải lấy lại khóa và kiểm tra cancellation fence. Session ID/URL được commit trước khi trả về Order.

**Hình đầy đủ:** [SVG](09b-seq-checkout-session.svg) · [PNG](09b-seq-checkout-session.png) · [PDF](09b-seq-checkout-session.pdf)

**Các phần để chèn báo cáo:** [Phần 1](report-pages/09b-seq-checkout-session-p01.svg) · [Phần 2](report-pages/09b-seq-checkout-session-p02.svg)

**Nguồn triển khai:**

- [services/payment/app/services/payments.py:_lock_order,_reserve,_materialize,create_payment](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/payment/app/services/payments.py)
- [services/payment/app/clients/stripe_gateway.py:StripeGateway.create_session](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/payment/app/clients/stripe_gateway.py)
- [services/payment/app/models.py:Payment](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/payment/app/models.py)

### 10 — Webhook thanh toán thành công

Payment xác minh chữ ký và completed/paid, commit trạng thái cùng event chưa processed rồi mới gọi Order. Sau callback được ACK, Payment đánh dấu processed. Redirect trình duyệt độc lập với webhook.

**Hình đầy đủ:** [SVG](10-seq-payment-webhook.svg) · [PNG](10-seq-payment-webhook.png) · [PDF](10-seq-payment-webhook.pdf)

**Các phần để chèn báo cáo:** [Phần 1](report-pages/10-seq-payment-webhook-p01.svg) · [Phần 2](report-pages/10-seq-payment-webhook-p02.svg) · [Phần 3](report-pages/10-seq-payment-webhook-p03.svg)

**Nguồn triển khai:**

- [services/payment/app/services/payments.py:handle_webhook](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/payment/app/services/payments.py)
- [services/payment/app/routers/public.py:stripe_webhook,payment_return](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/payment/app/routers/public.py)
- [services/order/app/services/orders.py:apply_payment_status](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/order/app/services/orders.py)
- [services/order/app/routers/internal.py:payment_status](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/order/app/routers/internal.py)

### 10b — Tạo shipment sau PAID

Order đăng ký BackgroundTasks chỉ khi SUCCEEDED thực sự cập nhật đơn sang PAID. Task chạy sau phản hồi callback và có retry giới hạn. Không có thứ tự hoàn tất cố định so với HTTP 200 webhook về Stripe.

**Hình đầy đủ:** [SVG](10b-seq-create-shipment.svg) · [PNG](10b-seq-create-shipment.png) · [PDF](10b-seq-create-shipment.pdf)

**Các phần để chèn báo cáo:** [Phần 1](report-pages/10b-seq-create-shipment-p01.svg) · [Phần 2](report-pages/10b-seq-create-shipment-p02.svg)

**Nguồn triển khai:**

- [services/order/app/routers/internal.py:payment_status](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/order/app/routers/internal.py)
- [services/order/app/services/orders.py:create_shipment_with_retry,tracking](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/order/app/services/orders.py)
- [services/order/app/config.py:Settings](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/order/app/config.py)
- [services/delivery/app/services/shipments.py:create_shipment](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/delivery/app/services/shipments.py)

### 10c — Nhận lại hoặc bỏ qua webhook

Sai chữ ký, ignored, unknown session, duplicate và event chưa processed là các nhánh khác nhau. Mất ACK cho phép Stripe gửi lại; Order kiểm tra trạng thái để tránh tác động lặp.

**Hình đầy đủ:** [SVG](10c-seq-webhook-retry.svg) · [PNG](10c-seq-webhook-retry.png) · [PDF](10c-seq-webhook-retry.pdf)

**Các phần để chèn báo cáo:** [Phần 1](report-pages/10c-seq-webhook-retry-p01.svg) · [Phần 2](report-pages/10c-seq-webhook-retry-p02.svg)

**Nguồn triển khai:**

- [services/payment/app/services/payments.py:handle_webhook](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/payment/app/services/payments.py)
- [services/payment/app/clients/order.py:OrderClient.report_payment](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/payment/app/clients/order.py)
- [services/order/app/services/orders.py:apply_payment_status](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/order/app/services/orders.py)

### 11 — Thanh toán lại / lấy lại Checkout

Customer chủ đơn có thể lấy lại Checkout khi Order PENDING hoặc PAYMENT_FAILED. Payment dùng lại phiên open/unpaid; chỉ thay phiên khi đủ điều kiện an toàn. Order lưu current_payment_id sau phản hồi.

**Hình đầy đủ:** [SVG](11-seq-retry.svg) · [PNG](11-seq-retry.png) · [PDF](11-seq-retry.pdf)

**Các phần để chèn báo cáo:** [Phần 1](report-pages/11-seq-retry-p01.svg) · [Phần 2](report-pages/11-seq-retry-p02.svg) · [Phần 3](report-pages/11-seq-retry-p03.svg)

**Nguồn triển khai:**

- [services/order/app/routers/public.py:pay_order](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/order/app/routers/public.py)
- [services/order/app/services/orders.py:pay_order,_lock_owned_order](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/order/app/services/orders.py)
- [services/order/app/clients/payment.py:PaymentClient.create](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/order/app/clients/payment.py)
- [services/payment/app/services/payments.py:create_payment,_materialize](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/payment/app/services/payments.py)

### 11b — Webhook hết hạn và chống sự kiện cũ

Expired chỉ đổi Payment PENDING thành FAILED. Chỉ báo FAILED của attempt mới nhất; Order kiểm tra current để loại callback cũ. Payment đã SUCCEEDED vẫn báo SUCCEEDED khi nhận expired.

**Hình đầy đủ:** [SVG](11b-seq-expired-payment.svg) · [PNG](11b-seq-expired-payment.png) · [PDF](11b-seq-expired-payment.pdf)

**Các phần để chèn báo cáo:** [Phần 1](report-pages/11b-seq-expired-payment-p01.svg) · [Phần 2](report-pages/11b-seq-expired-payment-p02.svg) · [Phần 3](report-pages/11b-seq-expired-payment-p03.svg)

**Nguồn triển khai:**

- [services/payment/app/services/payments.py:handle_webhook,current_payment_status](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/payment/app/services/payments.py)
- [services/order/app/services/orders.py:apply_payment_status](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/order/app/services/orders.py)
- [services/payment/app/clients/order.py:OrderClient.report_payment](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/payment/app/clients/order.py)
- [services/order/tests/test_reliability.py:test_old_failed_callback_does_not_change_new_pending_order](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/order/tests/test_reliability.py)
- [services/payment/tests/test_reliability.py:test_old_failed_callback_retry_not_forwarded_after_new_attempt](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/payment/tests/test_reliability.py)

### 12 — Hủy đơn PENDING

Order giữ khóa và kiểm tra PENDING, gọi Payment trước khi commit CANCELLED. Payment đã thu tiền trả 409; lỗi hoặc kết quả chưa rõ không được coi là hủy thành công.

**Hình đầy đủ:** [SVG](12-seq-cancel.svg) · [PNG](12-seq-cancel.png) · [PDF](12-seq-cancel.pdf)

**Các phần để chèn báo cáo:** [Phần 1](report-pages/12-seq-cancel-p01.svg) · [Phần 2](report-pages/12-seq-cancel-p02.svg)

**Nguồn triển khai:**

- [services/order/app/routers/public.py:cancel_order](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/order/app/routers/public.py)
- [services/order/app/services/orders.py:cancel_order](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/order/app/services/orders.py)
- [services/order/app/clients/payment.py:PaymentClient.expire](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/order/app/clients/payment.py)
- [services/payment/app/services/payments.py:expire_for_order](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/payment/app/services/payments.py)

### 12b — Đóng Checkout và ghi dấu hủy

Payment đóng phiên Stripe an toàn rồi commit CANCELLED và dấu hủy. Dấu hủy vẫn được ghi nếu chưa có payment PENDING; create đến muộn không vượt qua dấu hủy.

**Hình đầy đủ:** [SVG](12b-seq-expire-fence.svg) · [PNG](12b-seq-expire-fence.png) · [PDF](12b-seq-expire-fence.pdf)

**Các phần để chèn báo cáo:** [Phần 1](report-pages/12b-seq-expire-fence-p01.svg) · [Phần 2](report-pages/12b-seq-expire-fence-p02.svg) · [Phần 3](report-pages/12b-seq-expire-fence-p03.svg)

**Nguồn triển khai:**

- [services/payment/app/services/payments.py:expire_for_order,_materialize,_check_legacy_history](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/payment/app/services/payments.py)
- [services/payment/app/models.py:PaymentCancellation](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/payment/app/models.py)
- [services/payment/tests/test_reliability.py:test_cancel_fence_blocks_delayed_create_even_if_no_payment_exists](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/payment/tests/test_reliability.py)
- [services/payment/tests/test_reliability.py:test_cancel_recovers_uncertain_create_and_closes_it](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/payment/tests/test_reliability.py)

### 13 — Cập nhật / đồng bộ giao hàng

Admin cập nhật đúng thứ tự. Delivery commit status/event trước callback; HTTP 200 có thể kèm order_sync=FAILED. Gửi lại đúng DELIVERING/DELIVERED chỉ báo lại Order, không thêm event.

**Hình đầy đủ:** [SVG](13-seq-delivery.svg) · [PNG](13-seq-delivery.png) · [PDF](13-seq-delivery.pdf)

**Các phần để chèn báo cáo:** [Phần 1](report-pages/13-seq-delivery-p01.svg) · [Phần 2](report-pages/13-seq-delivery-p02.svg) · [Phần 3](report-pages/13-seq-delivery-p03.svg) · [Phần 4](report-pages/13-seq-delivery-p04.svg)

**Nguồn triển khai:**

- [services/delivery/app/services/shipments.py:update_status](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/delivery/app/services/shipments.py)
- [services/delivery/app/routers/public.py:update_shipment_status](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/delivery/app/routers/public.py)
- [services/delivery/app/clients/order.py:OrderClient.report_delivery](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/delivery/app/clients/order.py)
- [services/order/app/services/orders.py:apply_delivery_status](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/order/app/services/orders.py)
- [services/delivery/tests/test_shipments.py:test_order_sync_failure_keeps_status_and_resend_retries](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/delivery/tests/test_shipments.py)

### 13b — Tracking và tạo bù shipment

Order kiểm tra quyền sở hữu trước khi đọc Shipment. Chỉ PAID và thiếu Shipment mới thử tạo bù. Lỗi tạo bù được ghi log; GET Delivery lỗi khác 404 vẫn có thể trả lỗi ra ngoài.

**Hình đầy đủ:** [SVG](13b-seq-tracking.svg) · [PNG](13b-seq-tracking.png) · [PDF](13b-seq-tracking.pdf)

**Các phần để chèn báo cáo:** [Phần 1](report-pages/13b-seq-tracking-p01.svg) · [Phần 2](report-pages/13b-seq-tracking-p02.svg) · [Phần 3](report-pages/13b-seq-tracking-p03.svg)

**Nguồn triển khai:**

- [services/order/app/services/orders.py:tracking,get_order](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/order/app/services/orders.py)
- [services/order/app/clients/delivery.py:DeliveryClient.get_shipment,create_shipment](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/order/app/clients/delivery.py)
- [services/delivery/app/services/shipments.py:create_shipment](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/delivery/app/services/shipments.py)
- [services/order/tests/test_payment_flow.py:test_shipment_failure_keeps_order_paid_and_tracking_self_heals](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/order/tests/test_payment_flow.py)
- [services/order/tests/test_payment_flow.py:test_tracking_permissions_and_delivery_down](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/order/tests/test_payment_flow.py)

### 14 — Trạng thái Order

Sáu cạnh nghiệp vụ phản ánh domain.py. SUCCEEDED khi PAYMENT_FAILED và DELIVERED khi PAID dùng các bước bù hợp lệ trong cùng transaction. CANCELLED và COMPLETED không được mở lại.

**Hình đầy đủ:** [SVG](14-state-order.svg) · [PNG](14-state-order.png) · [PDF](14-state-order.pdf)

**Các phần để chèn báo cáo:** [Phần 1](report-pages/14-state-order.svg)

**Nguồn triển khai:**

- [services/order/app/domain.py](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/order/app/domain.py)
- [services/order/app/services/orders.py](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/order/app/services/orders.py)

### 15 — Trạng thái một Payment attempt

Hình mô tả một payment attempt. Late completed/paid có thể chuyển FAILED/CANCELLED sang SUCCEEDED để ghi nhận tiền đã nhận; không tự hoàn tiền hoặc mở lại Order. Retry mới không đổi cùng attempt về PENDING.

**Hình đầy đủ:** [SVG](15-state-payment.svg) · [PNG](15-state-payment.png) · [PDF](15-state-payment.pdf)

**Các phần để chèn báo cáo:** [Phần 1](report-pages/15-state-payment.svg)

**Nguồn triển khai:**

- [services/payment/app/domain.py](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/payment/app/domain.py)
- [services/payment/app/services/payments.py](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/payment/app/services/payments.py)

### 16 — Trạng thái Shipment và đồng bộ lại

CREATED → PICKING_UP → DELIVERING → DELIVERED là ba bước tiến hợp lệ. DELIVERED là trạng thái nghiệp vụ có xử lý đồng bộ nội bộ, không phải ký hiệu UML final có cạnh đi ra.

**Hình đầy đủ:** [SVG](16-state-shipment.svg) · [PNG](16-state-shipment.png) · [PDF](16-state-shipment.pdf)

**Các phần để chèn báo cáo:** [Phần 1](report-pages/16-state-shipment.svg)

**Nguồn triển khai:**

- [services/delivery/app/domain.py](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/delivery/app/domain.py)
- [services/delivery/app/services/shipments.py](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/delivery/app/services/shipments.py)

### 17 — Triển khai Docker Compose và ngrok

Bản ngrok CLI ngoài Docker có 13 container và 7 named volumes. Service container dùng :8000, DB :5432 nội bộ. Các cổng host bind localhost. Profile public là phương án 14 container thay cho CLI.

**Hình đầy đủ:** [SVG](17-deployment.svg) · [PNG](17-deployment.png) · [PDF](17-deployment.pdf)

**Các phần để chèn báo cáo:** [Phần 1](report-pages/17-deployment.svg)

**Nguồn triển khai:**

- [docker-compose.yml](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/docker-compose.yml)
- [monitoring/prometheus/prometheus.yml](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/monitoring/prometheus/prometheus.yml)
- [monitoring/grafana/provisioning/datasources/prometheus.yml](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/monitoring/grafana/provisioning/datasources/prometheus.yml)

### 18 — Thành phần phần mềm và phụ thuộc

Gateway proxy/OpenAPI là các nhánh riêng. Logic service gọi ORM, REST client hoặc StripeGateway theo trách nhiệm. HTTPX ServiceClient và Stripe SDK/RequestsClient được tách rõ; không phải mọi service có mọi adapter.

**Hình đầy đủ:** [SVG](18-component.svg) · [PNG](18-component.png) · [PDF](18-component.pdf)

**Các phần để chèn báo cáo:** [Phần 1](report-pages/18-component.svg)

**Nguồn triển khai:**

- [gateway/app/proxy.py](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/gateway/app/proxy.py)
- [gateway/app/openapi_merge.py](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/gateway/app/openapi_merge.py)
- [services/order/app/clients/base.py](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/order/app/clients/base.py)
- [services/payment/app/clients/stripe_gateway.py](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/payment/app/clients/stripe_gateway.py)
- [services/order/app/deps.py](https://github.com/0melett3-2/online-food-ordering-system/blob/0f9d822037e31a1540713d3143c1252e86bfcb89/services/order/app/deps.py)

## Các ranh giới cần giữ đúng khi viết thuyết minh

Gateway xác minh JWT và đặt lại X-User-Id/X-User-Role; `forward_headers` không gắn X-Internal-Key cho public router. X-Internal-Key thuộc các REST endpoint nội bộ. Vì vậy không mô tả cùng một cơ chế cho hai đường gọi này.

Checkout return không cập nhật PAID. Payment xác minh webhook, cập nhật Payment và gọi Order. Tác vụ tạo Shipment chạy sau phản hồi callback của Order, độc lập với thời điểm Payment trả 200 webhook.

Phí Shipment được Delivery tính lại từ cùng địa chỉ và cấu hình hiện hành. Cùng địa chỉ/cấu hình cho cùng giá trị; code không truyền snapshot phí từ Order khi tạo Shipment. Nếu cấu hình phí đổi giữa hai thời điểm, sơ đồ không bảo đảm hai phí vẫn bằng nhau.

BackgroundTasks không phải durable queue. Giao dịch database cục bộ, khóa dòng, advisory lock, idempotency key và event dedupe giảm lỗi lặp/đồng thời nhưng không tạo distributed transaction hoặc bảo đảm exactly-once.

Một số hình tập trung vào nhánh chính và ghi rõ ngoại lệ trong chú thích; validation 422, timeout, lost response và các cuộc đua không thể được coi là đã kiểm thử mới chỉ vì xuất hiện trong hình.
