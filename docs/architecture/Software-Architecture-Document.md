# Software Architecture Document
## Online Food Ordering System


Môn Kiến trúc Hướng Dịch vụ (504070) · HK1/2026–2027 · Đại học Tôn Đức Thắng  
Phiên bản thiết kế theo commit `f4d8a4120865ff2cf0b9e149215fc3e6a06c975c` · 13/12/2026


## 1. Mục tiêu và phạm vi
Hệ thống đặt đồ ăn trực tuyến minh họa kiến trúc hướng dịch vụ thông qua bốn nghiệp vụ cốt lõi: quản lý nhà hàng và thực đơn, đặt hàng, thanh toán Stripe Test Mode, giao hàng và theo dõi. Auth là chức năng hỗ trợ. Client sử dụng Swagger UI hoặc Postman; không triển khai frontend thương mại, hoàn tiền, message broker hay tích hợp hãng vận chuyển.

## 2. Kiến trúc và trách nhiệm
| Thành phần | Cổng host | Database | Trách nhiệm |
|---|---:|---|---|
| API Gateway | 8000 | Không có | JWT, allowlist, proxy, OpenAPI gộp, readiness |
| Auth | 8001 | auth_db | Đăng ký customer, login, cấp JWT |
| Restaurant | 8002 | restaurant_db | Nhà hàng, thực đơn, lookup giá và trạng thái |
| Order | 8003 | order_db | Tạo/hủy đơn, điều phối payment và shipment |
| Payment | 8004 | payment_db | Stripe Checkout, webhook, đối soát |
| Delivery | 8005 | delivery_db | Báo giá ship giả lập, shipment, lịch sử |

Cổng service bên trong container là 8000; PostgreSQL 5432 nội bộ. Stack dùng Python 3.12, FastAPI, SQLAlchemy đồng bộ, PostgreSQL 16, HTTPX, Stripe 17.1.0, Docker Compose, Prometheus và Grafana. Gateway dùng HTTPX async.

## 3. Quyết định kiến trúc
**Sở hữu dữ liệu.** Mỗi service truy cập database của riêng mình. Các ID liên service là tham chiếu logic, không có FK xuyên DB. Order lưu snapshot tên và giá món để đơn cũ không thay đổi.

**Điều phối.** Order là nguồn trạng thái đơn; Payment và Delivery sở hữu trạng thái nghiệp vụ riêng. REST đồng bộ cho lời gọi trực tiếp, webhook và background task hỗ trợ cập nhật sau commit. Không có distributed transaction hoặc broker.

**Độ tin cậy.** Order khóa dòng và refresh khi khóa; Payment dùng advisory lock PostgreSQL theo order_id, partial unique index PENDING, lưu tham số Stripe cùng idempotency key trước cuộc gọi mạng. payment_cancellations chặn yêu cầu đến muộn sau hủy. Callback sau commit giảm nguy cơ vòng khóa.

**Bảo mật.** JWT HS256, bcrypt, phân quyền customer/admin và kiểm tra quyền sở hữu; Gateway loại bỏ header định danh từ client, gắn lại danh tính xác minh, chặn /internal/*; nội bộ dùng X-Internal-Key. Webhook xác thực chữ ký trên body thô. Các cổng host bind 127.0.0.1, DB không publish. Gateway /metrics yêu cầu Bearer token và từ chối X-Forwarded-For.

**Xử lý lỗi.** 422 validation, 401 thiếu/sai JWT, 403 sai role, 404 không tồn tại hoặc không thuộc người gọi, 409 xung đột, 502 upstream bất thường, 503 không sẵn sàng. Retry có giới hạn với lời gọi an toàn; X-Request-ID và log JSON hỗ trợ truy vết.

## 4. Hợp đồng REST nội bộ
Mọi lời gọi nội bộ dùng `X-Internal-Key`.

| Hướng gọi | Endpoint | Mục đích |
|---|---|---|
| Order → Restaurant | POST /internal/menu-items/lookup | Tra cứu món, giá, trạng thái |
| Order → Delivery | POST /internal/shipping-fee | Báo giá từ địa chỉ |
| Order → Payment | POST /internal/payments | Tạo hoặc dùng lại checkout |
| Order → Payment | POST /internal/payments/{order_id}/expire | Đóng phiên và ghi dấu hủy |
| Order → Payment | GET /internal/payments/{order_id}/current | Xác nhận callback FAILED hiện hành |
| Payment → Order | PATCH /internal/orders/{order_id}/payment-status | SUCCEEDED hoặc FAILED, payment_id |
| Order → Delivery | POST /internal/shipments | Tạo shipment theo order_id |
| Order → Delivery | GET /internal/shipments/order/{order_id} | Lấy tracking |
| Delivery → Order | PATCH /internal/orders/{order_id}/delivery-status | DELIVERING hoặc DELIVERED |

## 5. Luồng nghiệp vụ
**Tạo đơn.** Customer gửi items (menu_item_id, quantity), delivery_address, note tùy chọn. Order suy ra restaurant_id từ lookup; giá không lấy từ client. Một đơn chỉ chứa món cùng nhà hàng hoạt động, còn hàng; 1–20 dòng, mỗi dòng 1–20 món, không trùng ID. subtotal = tổng giá × số lượng; total_amount = subtotal + shipping_fee. Giới hạn mặc định 100 triệu VND. Commit PENDING trước khi tạo checkout; lỗi Payment giữ đơn PENDING và trả thông tin retry.

**Thanh toán.** Payment ưu tiên phiên còn mở, chỉ thay thế phiên khi Stripe xác nhận hết hạn và chưa thu tiền. Phiên chưa xác minh phải đối soát, không cấp khóa mới; reservation quá 23 giờ chưa rõ kết quả bị chặn. Stripe 17.1.0, allowed_payment_method_types=[card], TTL mặc định 60 phút. VND truyền trực tiếp; USD test quy đổi theo cấu hình. Webhook completed chỉ xử lý khi paid; expired chỉ đưa PENDING sang FAILED. Sự kiện unique theo stripe_event_id, processed=false cho phép gửi lại. Signed paid event đến muộn vẫn ghi SUCCEEDED và log bất thường; không mở lại Order CANCELLED.

**Giao hàng.** Sau PAID, Order tạo shipment bằng BackgroundTasks, thử mặc định 3 lần với backoff 1s/2s; tracking có thể tạo lại nếu PAID nhưng thiếu shipment. Delivery dùng khoảng cách giả lập 1–10 km từ MD5 địa chỉ chuẩn hóa (không dùng cho bảo mật); 12.000đ cho 3 km đầu, mỗi km vượt thêm 4.000đ mặc định. UNIQUE(order_id) bảo đảm một shipment. Giao hàng tiến CREATED → PICKING_UP → DELIVERING → DELIVERED; chỉ hai bước cuối báo Order. Nếu callback lỗi, shipment vẫn lưu, trả order_sync FAILED; admin gửi lại cùng trạng thái để đồng bộ.

## 6. Triển khai và giám sát
13 container mặc định: 6 ứng dụng, 5 DB, 2 monitoring. ngrok CLI đưa riêng Gateway ra Internet; profile public là tùy chọn thay thế. Prometheus scrape 5 giây, evaluate 15 giây, retention 7 ngày; Grafana provision datasource và dashboard. ServiceDown dùng `up == 0` trong 30 giây. Các bộ đếm phản ánh sự kiện kể từ lúc process chạy, không phải bảng tồn trạng thái; reset khi process restart. Dashboard chưa có panel riêng cho shipment dù metric tồn tại.

## 7. Danh mục sơ đồ
Các hình dưới đây dùng nhãn tiếng Anh nhất quán với tên class, route, trạng thái và bảng trong mã nguồn. SVG thích hợp để chèn Word; PNG dùng khi cần tương thích. DOT/JSON là nguồn sơ đồ. Nét đứt ở sequence là phản hồi; ở state/ERD là ngoại lệ hoặc quan hệ logic tùy chú thích.

### 7.1. Use Case Diagram

![Use Case Diagram](../diagrams/01-use-case.svg)

Guest, Customer, Admin và Stripe; nhóm thao tác liên quan được gộp cho dễ đọc. Auth là chức năng hỗ trợ.

**Nguồn:** `gateway/app/rules.py; services/*/app/routers/public.py`.

### 7.2. System Architecture

![System Architecture](../diagrams/02-architecture.svg)

Gateway định tuyến; Order điều phối bằng REST; Payment gọi Stripe và nhận webhook; mỗi service sở hữu DB riêng. Monitoring được tách ở sơ đồ triển khai.

**Nguồn:** `docker-compose.yml; gateway/app/routes.py; services/*/app/clients/`.

### 7.3. ERD - auth_db

![ERD - auth_db](../diagrams/03-erd-auth.svg)

PK = khóa chính; FK = khóa ngoại vật lý; REF = ID liên service; UQ = unique; IDX = index; ? = nullable. Quan hệ 1 : 0..* theo ràng buộc DB.

**Nguồn:** `services/auth/app/models.py`.

### 7.4. ERD - restaurant_db

![ERD - restaurant_db](../diagrams/04-erd-restaurant.svg)

PK = khóa chính; FK = khóa ngoại vật lý; REF = ID liên service; UQ = unique; IDX = index; ? = nullable. Quan hệ 1 : 0..* theo ràng buộc DB.

**Nguồn:** `services/restaurant/app/models.py`.

### 7.5. ERD - order_db

![ERD - order_db](../diagrams/05-erd-order.svg)

PK = khóa chính; FK = khóa ngoại vật lý; REF = ID liên service; UQ = unique; IDX = index; ? = nullable. Quan hệ 1 : 0..* theo ràng buộc DB.

**Nguồn:** `services/order/app/models.py; app/migrations.py`.

### 7.6. ERD - payment_db

![ERD - payment_db](../diagrams/06-erd-payment.svg)

PK = khóa chính; FK = khóa ngoại vật lý; REF = ID liên service; UQ = unique; IDX = index; ? = nullable. Quan hệ 1 : 0..* theo ràng buộc DB.

**Nguồn:** `services/payment/app/models.py; app/migrations.py`.

### 7.7. ERD - delivery_db

![ERD - delivery_db](../diagrams/07-erd-delivery.svg)

PK = khóa chính; FK = khóa ngoại vật lý; REF = ID liên service; UQ = unique; IDX = index; ? = nullable. Quan hệ 1 : 0..* theo ràng buộc DB.

**Nguồn:** `services/delivery/app/models.py`.

### 7.8. Sequence - Login and authenticated request

![Sequence - Login and authenticated request](../diagrams/08-seq-auth.svg)

Đăng nhập qua Auth; Gateway tự xác minh JWT và gắn danh tính khi gọi API tiếp theo. Sai thông tin đăng nhập hoặc JWT trả 401.

**Nguồn:** `services/auth/app/routers/public.py; services/auth/app/services/users.py; gateway/app/proxy.py`.

### 7.9. Sequence - Create order

![Sequence - Create order](../diagrams/09-seq-create-order.svg)

Restaurant/Delivery lỗi trước commit: không tạo đơn. Payment lỗi sau commit: 503 PAYMENT_UNAVAILABLE, đơn PENDING và có thể /pay.

**Nguồn:** `services/order/app/services/orders.py:create_order; services/payment/app/services/payments.py:create_payment`.

### 7.10. Sequence - Stripe payment and webhook

![Sequence - Stripe payment and webhook](../diagrams/10-seq-payment-webhook.svg)

Luồng thành công; redirect và webhook độc lập về thời điểm, background shipment cũng không có thứ tự hoàn tất bảo đảm so với HTTP 200 webhook. Return page không xác nhận tiền. Nếu callback thất bại, Payment trả 500 để Stripe gửi lại.

**Nguồn:** `services/payment/app/services/payments.py:handle_webhook; services/order/app/routers/internal.py; services/order/app/services/orders.py`.

### 7.11. Sequence - Expired payment and retry

![Sequence - Expired payment and retry](../diagrams/11-seq-retry.svg)

Chỉ retry với PENDING/PAYMENT_FAILED. Phiên PENDING còn hạn được dùng lại; không tạo phiên mới khi đã trả tiền hoặc kết quả cũ chưa xác minh. Callback FAILED cũ bị bỏ qua.

**Nguồn:** `services/payment/app/services/payments.py; services/order/app/services/orders.py:pay_order,apply_payment_status`.

### 7.12. Sequence - Cancel pending order

![Sequence - Cancel pending order](../diagrams/12-seq-cancel.svg)

Nhánh minh họa khi có phiên mở chưa thanh toán. Nếu không có payment, vẫn ghi cancellation fence; nếu đã thanh toán trả 409; không rõ kết quả/timeout thì không hủy Order.

**Nguồn:** `services/order/app/services/orders.py:cancel_order; services/payment/app/services/payments.py:expire_for_order`.

### 7.13. Sequence - Shipment status and tracking

![Sequence - Shipment status and tracking](../diagrams/13-seq-delivery.svg)

Admin cập nhật theo đúng thứ tự; PICKING_UP không báo Order. Nếu đồng bộ thất bại, shipment vẫn lưu, order_sync FAILED; gửi lại DELIVERING/DELIVERED để đồng bộ mà không thêm event.

**Nguồn:** `services/delivery/app/services/shipments.py; services/order/app/services/orders.py:apply_delivery_status,tracking`.

### 7.14. State Machine - Order

![State Machine - Order](../diagrams/14-state-order.svg)

COMPLETED/CANCELLED là trạng thái cuối. Callback DELIVERED đến khi PAID đi qua DELIVERING rồi COMPLETED; SUCCEEDED đến khi PAYMENT_FAILED có thể khôi phục qua PENDING.

**Nguồn:** `services/order/app/domain.py; services/order/app/services/orders.py`.

### 7.15. State Machine - Payment

![State Machine - Payment](../diagrams/15-state-payment.svg)

Mỗi node là trạng thái của một payment attempt; thử lại tạo attempt mới khi an toàn. SUCCEEDED đến muộn vẫn được ghi nhận để đối soát, không tự mở lại Order đã hủy.

**Nguồn:** `services/payment/app/domain.py; services/payment/app/services/payments.py`.

### 7.16. State Machine - Shipment

![State Machine - Shipment](../diagrams/16-state-shipment.svg)

Không nhảy bước/đi lùi; tự lặp ở DELIVERING/DELIVERED là yêu cầu đồng bộ lại, không phải chuyển trạng thái mới.

**Nguồn:** `services/delivery/app/domain.py; services/delivery/app/services/shipments.py`.

### 7.17. Deployment Diagram

![Deployment Diagram](../diagrams/17-deployment.svg)

Bản nghiệm thu dùng ngrok CLI trên Windows. Profile public trong Compose là phương án thay thế; khi bật sẽ thêm container ngrok (14). 2 named volume riêng cho monitoring ngoài 5 DB volume.

**Nguồn:** `docker-compose.yml; monitoring/prometheus/prometheus.yml`.

### 7.18. Component Diagram

![Component Diagram](../diagrams/18-component.svg)

Mẫu phân lớp logic; Auth/Restaurant có logic khác với Order/Payment/Delivery, không phải mọi service đều có client outbound nghiệp vụ hoặc domain.py. Stripe adapter dùng SDK riêng.

**Nguồn:** `gateway/app/{main,proxy,rules,security,openapi_merge}.py; services/*/app/{routers,services,models,schemas,clients}`.

## 8. Kết quả nghiệm thu
| Hạng mục | Kết quả / giới hạn |
|---|---|
| Pytest | 401/401, gồm 6 ca PostgreSQL concurrency; ghi nhận trước thay đổi cấu hình cuối. |
| Nghiệp vụ | 6/6 phase; các phase webhook giả lập không thay thế giao dịch Stripe thật. |
| Local E2E | Order #38, 185.000 VND, COMPLETED; shipment #5 DELIVERED. |
| Public E2E | 6/6 kiểm tra API; Stripe Test Mode và tracking qua ngrok đạt theo xác nhận của người kiểm thử. |
| Monitoring | 6/6 targets UP, dashboard 10 panel, ServiceDown inactive / ok; chưa kiểm tra firing. |
| Clean deployment | Build 75/75 (có cache), 13/13 container chạy, 11 healthy, gateway ready 5/5, seed nhà hàng và Prometheus 6/6 UP; chưa có log xác nhận login, Swagger và Grafana trên clone. |

## 9. Lưu ý trước khi nộp
**Cấu hình mẫu.** GF_SECURITY_ADMIN_PASSWORD vẫn có giá trị không rỗng trong .env.example. Nếu trùng giá trị thực tế đã push, đổi mật khẩu Grafana thực tế và xử lý lịch sử; nên để trống mẫu. Không đổi .env tùy tiện.

**Postman.** postman/environment.json vẫn có mật khẩu demo cũ. Xóa giá trị password mẫu hoặc thay bằng placeholder trống; nhập giá trị riêng khi sử dụng.

**Demo script.** scripts/load_demo.py đã đọc CUSTOMER_PASSWORD hoặc hỏi nhập; docstring còn nhắc mật khẩu cũ. Cập nhật chú thích.

**Phạm vi đảm bảo.** Không khẳng định production-ready, exactly-once hoặc phục hồi tự động mọi lỗi. Callback và background task không thay thế durable queue; thanh toán bất định cần đối soát. Không kiểm thử lại runtime khi tạo tài liệu.

## 10. Tài liệu tham chiếu
- Mã nguồn commit f4d8a41, README.md, FIXES.md, docker-compose.yml, docs/api/*.openapi.json.
- Tài liệu đặc tả phạm vi và thiết kế v1.0 (09/12/2026), Online Food Ordering System.
- Final Project Proposal: Online Food Ordering System (Sample).
- Phiếu chấm điểm cuối kỳ môn Kiến trúc Hướng Dịch vụ 504070, HK1/2026–2027.
- Log kiểm thử pytest, các phase PowerShell, Docker Compose, Prometheus và ảnh Grafana trong quá trình nghiệm thu.
