# Online Food Ordering System

Trạng thái: **đủ 4 chức năng nghiệp vụ cốt lõi** (Restaurant & Menu, Order, Payment qua Stripe Test Mode, Delivery) và luồng
end-to-end: đặt đơn, thanh toán, `PAID`, tạo shipment, giao hàng, `COMPLETED`.
5 service FastAPI, 5 PostgreSQL riêng, API Gateway, Prometheus, Grafana (dashboard dựng sẵn) và ngrok (tùy chọn). Đặc tả đầy đủ nằm trong tài liệu thiết kế của dự án.

## Thành viên và phân công công việc

### Danh sách thành viên

| STT | Mã số sinh viên | Họ và tên | Phạm vi phụ trách chính |
|---|---|---|---|
| 1 | 52400099 | Phan Công Huân | Đơn hàng, thanh toán và tích hợp Stripe |
| 2 | 52400097 | Võ Minh Tân | API Gateway, xác thực, bảo mật và triển khai |
| 3 | 52400222 | Võ Nguyễn Uyển Nhi | Nhà hàng, thực đơn, giao hàng và giám sát |

Mục tiêu phân công là cân bằng khối lượng theo độ phức tạp của từng cụm chức năng và phần việc tài liệu tương ứng.
Mỗi thành viên phụ trách thiết kế, hiện thực, kiểm thử, sơ đồ và nội dung báo cáo cho phạm vi của mình;
các luồng liên service được phối hợp kiểm tra chung. Bảng dưới mô tả trách nhiệm được phân công, không phải thống kê tỷ lệ đóng góp đã hoàn thành.

### Bảng phân công project

| Hạng mục | Phan Công Huân | Võ Minh Tân | Võ Nguyễn Uyển Nhi |
|---|---|---|---|
| **Phân tích nghiệp vụ và thiết kế** | Quy tắc tạo, hủy, thanh toán lại đơn; tính tiền và vòng đời Order, Payment. | Kiến trúc tổng thể; trách nhiệm Gateway; tác nhân, quyền truy cập và ranh giới giao tiếp nội bộ. | Phạm vi nhà hàng, thực đơn, giao hàng; ca sử dụng và nhu cầu giám sát hệ thống. |
| **Phát triển service** | `services/order/`, `services/payment/`: quản lý đơn, dữ liệu món tại thời điểm đặt, Stripe Checkout và xử lý webhook. | `gateway/`, `services/auth/`: định tuyến, đăng ký, đăng nhập, JWT, phân quyền và bảo vệ API. | `services/restaurant/`, `services/delivery/`: quản lý nhà hàng, món ăn, báo giá ship, shipment và lịch sử giao hàng. |
| **Dữ liệu và tích hợp** | Dữ liệu Order/Payment; chống xử lý lặp; đồng bộ thanh toán với đơn hàng; phối hợp luồng tạo shipment. | Dữ liệu Auth; xác minh JWT tại Gateway; chuyển tiếp danh tính và khóa nội bộ; cấu hình kết nối giữa các service. | Dữ liệu Restaurant/Delivery; API tra cứu món, báo giá ship; tạo shipment và đồng bộ trạng thái giao hàng với Order. |
| **Cấu hình, triển khai và giám sát** | Cấu hình Stripe Test Mode, Checkout và webhook; phối hợp kiểm tra callback qua địa chỉ công khai. | Dockerfile, Docker Compose, biến môi trường, healthcheck và ngrok; hướng dẫn khởi chạy hệ thống. | Cấu hình Prometheus, Grafana, dashboard và rule `ServiceDown`; kiểm tra metrics và trạng thái các target. |
| **Kiểm thử và xử lý lỗi** | Test Order/Payment; chủ trì phase 4–5; kiểm thử yêu cầu lặp, xử lý đồng thời và các lỗi trong luồng thanh toán. | Test Gateway/Auth; chủ trì phase 1–2; kiểm thử xác thực, phân quyền, truy cập nội bộ và cấu hình triển khai. | Test Restaurant/Delivery; chủ trì phase 3 và 6; kiểm thử quy tắc món ăn, phí ship, chuyển trạng thái và giám sát. |
| **Sơ đồ thiết kế** | ERD, trạng thái và sơ đồ tuần tự cho Order/Payment; luồng tạo đơn, thanh toán, hủy và thanh toán lại. | Sơ đồ kiến trúc, thành phần, triển khai và xác thực; phần dữ liệu Auth. | Use Case; ERD Restaurant/Delivery; trạng thái Shipment và luồng giao hàng. |
| **Tài liệu API và hướng dẫn** | OpenAPI, ví dụ request/response và phần README cho Order/Payment. | OpenAPI Gateway/Auth; hướng dẫn cài đặt, xác thực và triển khai trong README. | OpenAPI Restaurant/Delivery; hướng dẫn nghiệp vụ giao hàng và giám sát trong README. |

Phân công phase thể hiện người chủ trì. Khi một bài kiểm tra đi qua nhiều service, các thành viên phụ trách service liên quan cùng kiểm tra và xử lý lỗi.

### Bảng phân công báo cáo

| Nội dung | Thành viên chủ trì | Phân công cụ thể |
|---|---|---|
| **Chương 1 — Tổng quan và yêu cầu hệ thống** | Võ Nguyễn Uyển Nhi | Nhi tổng hợp bối cảnh, mục tiêu, phạm vi và Use Case; Huân bổ sung yêu cầu đơn hàng/thanh toán; Tân bổ sung yêu cầu chất lượng và quyền truy cập. |
| **Chương 2 — Kiến trúc và giao tiếp dịch vụ** | Võ Minh Tân | Tân tổng hợp kiến trúc, cấu trúc phần mềm, giao tiếp và bảo mật; Huân và Nhi bổ sung các lời gọi và cách xử lý lỗi của service phụ trách. |
| **Chương 3 — Thiết kế dữ liệu và trạng thái** | Cả ba thành viên | Huân viết Order/Payment; Tân viết Auth và nguyên tắc tổ chức dữ liệu; Nhi viết Restaurant/Delivery. Mỗi người phụ trách ERD và mô tả trạng thái tương ứng. |
| **Chương 4 — Chức năng và xử lý nghiệp vụ** | Cả ba thành viên | Tân viết tổ chức API và quyền sử dụng; Huân viết tạo đơn, tính tiền, thanh toán, webhook và hủy đơn; Nhi viết giao hàng, theo dõi đơn và phối hợp kiểm tra dữ liệu thực đơn. |
| **Chương 5 — Triển khai, giám sát và đánh giá** | Cả ba thành viên | Tân viết mô hình triển khai; Nhi viết giám sát; Huân tổng hợp luồng kiểm thử đặt hàng–thanh toán. Mỗi người cung cấp và giải thích kết quả kiểm thử trong phạm vi phụ trách. |
| **Chương 6 — Kết luận; hoàn thiện tài liệu** | Cả ba thành viên | Cùng tổng hợp kết quả, giới hạn của hệ thống và tài liệu tham khảo; mỗi người rà soát nội dung, hình, bảng và định dạng phần mình. Cả nhóm kiểm tra tính nhất quán giữa báo cáo, sơ đồ, API và mã nguồn. |

### Phối hợp và rà soát chung

- **Rà soát chéo:** Huân rà soát phần của Tân; Tân rà soát phần của Nhi; Nhi rà soát phần của Huân. Các vấn đề liên service được trao đổi giữa những người phụ trách.
- **Tích hợp hệ thống:** cả ba cùng kiểm tra luồng đặt món, thanh toán, tạo shipment, giao hàng và hoàn tất đơn; đồng thời đối chiếu kết quả với dashboard.
- **Báo cáo và trình bày:** thống nhất một mẫu trình bày; mỗi thành viên hoàn thiện nội dung, sơ đồ và slide cho phần mình phụ trách, đồng thời cùng rà soát báo cáo và tham gia demo, hỏi đáp.

## Cấu trúc

```text
.
├── docker-compose.yml
├── .env.example
├── gateway/                       # FastAPI async proxy
├── services/
│   ├── _template/                 # khung chuẩn, KHÔNG chạy trực tiếp
│   └── auth/ restaurant/ order/ payment/ delivery/
├── monitoring/
│   ├── prometheus/ (prometheus.yml, alerts.yml)
│   └── grafana/ (provisioning/, dashboards/overview.json)
├── postman/                       # collection.json, environment.json
└── scripts/
    ├── clone_template.sh          # tạo service mới từ _template
    ├── check_phase1.ps1 ... check_phase6.ps1   # kiểm tra từng giai đoạn trên Windows
    ├── load_demo.py               # tạo lưu lượng mẫu cho Grafana
    └── export_openapi.sh          # xuất openapi.json của từng service vào docs/api/
```

## Chạy hệ thống

```bash
cp .env.example .env     # Windows PowerShell: Copy-Item .env.example .env
# Điền: INTERNAL_API_KEY, 5 biến *_DB_PASSWORD, GF_SECURITY_ADMIN_PASSWORD,
# JWT_SECRET (>= 32 ký tự), SEED_ADMIN_PASSWORD, SEED_CUSTOMER_PASSWORD, METRICS_TOKEN
# METRICS_TOKEN: python -c "import secrets; print(secrets.token_urlsafe(32))"
docker compose up -d --build
docker compose ps        # chờ mọi container healthy (lần đầu mất vài phút)
```

| Thành phần | Địa chỉ |
|---|---|
| Gateway (điểm vào duy nhất, ngrok trỏ vào đây) | http://localhost:8000 (Swagger gộp của mọi service tại `/docs`) |
| Từng service (chỉ máy host, để mở Swagger) | http://localhost:8001 đến 8005 (`/docs`) |
| Prometheus | http://localhost:9090 (Status → Targets) |
| Grafana | http://localhost:3000 (user `admin`, mật khẩu `GF_SECURITY_ADMIN_PASSWORD`) |

Cổng 8001 auth, 8002 restaurant, 8003 order, 8004 payment, 8005 delivery. Trong container mọi service lắng nghe cổng 8000. Gateway và Grafana cũng bind vào localhost trên host; ngrok trong Docker vẫn gọi được `gateway:8000`.
Database không publish cổng ra host.

## Kiểm tra

Windows PowerShell (tự động):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\check_phase1.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\check_phase2.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\check_phase3.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\check_phase4.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\check_phase5.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\check_phase6.ps1
```

Giai đoạn 4 đến 6 cần khóa Stripe test trong `.env` (Order tạo phiên thanh toán thật ở chế độ test). `check_phase5.ps1` và `check_phase6.ps1`
không cần nhập thẻ: script tự gửi webhook giả lập đã ký bằng `STRIPE_WEBHOOK_SECRET`. Chỉ chạy trên dữ liệu demo riêng với Stripe Test Mode; đây không phải bằng chứng đã thu tiền trên Stripe. Không chạy song song với demo webhook thật.
Cả hai cũng thử dừng/bật lại `order-service` (thêm `-SkipFailureTests` để bỏ).

`check_phase4.ps1` mặc định tự dừng rồi bật lại `restaurant-service` và `delivery-service` để thử lỗi 503; thêm `-SkipFailureTests` để bỏ phần này.

Thủ công giai đoạn 1 (dùng `curl.exe` trên PowerShell):

```bash
curl localhost:8000/ready                        # Gateway gọi /health của 5 service, mong đợi 200
curl -i localhost:8001/internal/ping             # 403 (thiếu X-Internal-Key)
docker compose stop payment-service
curl -i localhost:8000/payments/order/1          # 401 (cần token); với token hợp lệ: 503 UPSTREAM_UNAVAILABLE
curl -i localhost:8000/ready                     # 503, "payment":"down"
docker compose start payment-service
```

Thủ công giai đoạn 2 (PowerShell):

```powershell
$gw = "http://localhost:8000"
Invoke-RestMethod -Method Post "$gw/auth/register" -ContentType "application/json" `
  -Body '{"email":"a@example.com","password":"MatKhau123","full_name":"A"}'
$t = (Invoke-RestMethod -Method Post "$gw/auth/login" -ContentType "application/json" `
  -Body '{"email":"a@example.com","password":"MatKhau123"}').access_token
Invoke-RestMethod "$gw/auth/me" -Headers @{ Authorization = "Bearer $t" }
```

Prometheus → Status → Targets phải hiện 6 target `UP`. Grafana → Explore chạy `up` để thấy dữ liệu.

## Chạy test (không cần Docker hay Postgres)

```bash
cd gateway                       # hoặc services/<tên>
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1      Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
pytest
```

Test dùng SQLite trong bộ nhớ và client giả, nên chỉ kiểm tra logic, không thay thế việc chạy thật với Docker.

## Thêm service mới

```bash
scripts/clone_template.sh <tên>
```

Rồi thêm khối `<tên>-db` và `<tên>-service` vào `docker-compose.yml` theo mẫu của `auth`, thêm volume `<tên>_db_data`,
thêm job vào `monitoring/prometheus/prometheus.yml` và tiền tố vào `gateway/app/routes.py`.

## Quy ước trong template

- **Lỗi** luôn có dạng `{"code", "message", "details"}`; lỗi validate 422 không phản hồi lại dữ liệu người dùng gửi.
- **Danh tính**: `get_current_user` đọc `X-User-Id`, `X-User-Role` do Gateway gắn; `require_role("admin")` kiểm tra quyền.
- **Nội bộ**: router có tiền tố `/internal` tự yêu cầu `X-Internal-Key`.
- **Gọi service khác**: `ServiceClient` (`app/clients/base.py`): timeout, retry GET, 503 khi không phản hồi, 502 khi nhận 5xx, đếm lỗi vào `inter_service_call_errors_total`.
- **Khởi động**: chờ DB (retry), `create_all()`, rồi `run_seed()` (chỉ chèn khi bảng rỗng).
- **Metrics**: `/metrics` có `http_requests_total` với mã trạng thái chính xác; `/health`, `/ready`, `/metrics` bị loại khỏi thống kê.

## Gateway (giai đoạn 2)

- **Danh sách trắng route** (`gateway/app/rules.py`): chỉ method và đường dẫn có trong bảng mới được chuyển tiếp, mọi thứ khác 404.
  Mỗi route có mức truy cập `PUBLIC`, `AUTHENTICATED` hoặc `ADMIN`.
- **JWT**: chỉ chấp nhận HS256, bắt buộc có `exp`, `sub` (số), `role` (`customer` hoặc `admin`). Thiếu token hoặc sai: 401
  (`UNAUTHORIZED`, `INVALID_TOKEN`, `TOKEN_EXPIRED`); sai role: 403. Token sai trên route công khai được coi là ẩn danh.
- **Danh tính**: Gateway xóa `X-User-Id`, `X-User-Role`, `X-Internal-Key`, `Authorization` do client gửi, rồi đặt lại
  `X-User-Id` và `X-User-Role` từ JWT. Service phía dưới chỉ đọc hai header này.
- Route công khai vẫn nhận danh tính nếu client gửi token hợp lệ (để service biết admin đang gọi).
- Chuyển tiếp nguyên vẹn method, query, body thô và header khác (cần cho chữ ký webhook Stripe).
- Từ chối đường dẫn có `.` hoặc `..` (kể cả dạng mã hóa) và mọi `/internal/*`.
- `/metrics` của Gateway yêu cầu `Authorization: Bearer <METRICS_TOKEN>` và không chấp nhận request có `X-Forwarded-For`. Compose cung cấp token cho Prometheus qua secret file, không ghi token vào cấu hình Prometheus.
- Metric: `gateway_upstream_requests_total`, `gateway_upstream_errors_total`, `gateway_auth_failures_total{reason}`.

## Auth service (giai đoạn 2)

| Method | Đường dẫn | Mô tả |
|---|---|---|
| POST | `/auth/register` | Đăng ký, role luôn là `customer`, email chuẩn hóa chữ thường, mật khẩu 8 đến 72 byte |
| POST | `/auth/login` | Trả `access_token` (JWT), `expires_in` (giây) |
| GET | `/auth/me` | Thông tin người đang đăng nhập |

Mật khẩu băm bcrypt. Đăng nhập sai (email lạ hay sai mật khẩu) trả cùng một phản hồi và tốn thời gian như nhau.
Tài khoản mẫu (admin và customer) được tạo từ `SEED_*` khi bảng `users` còn rỗng.

## Restaurant service (giai đoạn 3)

| Method | Đường dẫn | Quyền | Mô tả |
|---|---|---|---|
| GET | `/restaurants` | công khai | Danh sách nhà hàng đang hoạt động, phân trang. Admin thêm `?include_inactive=true` để xem cả nhà hàng đã ngừng |
| GET | `/restaurants/{id}` | công khai | Chi tiết (nhà hàng đã ngừng: 404 với người ngoài, admin vẫn xem được) |
| GET | `/restaurants/{id}/menu` | công khai | Mọi món, kể cả món tạm hết (cờ `is_available`) |
| POST | `/restaurants` | admin | Thêm nhà hàng |
| PUT | `/restaurants/{id}` | admin | Thay toàn bộ (bắt buộc `is_active`, tránh vô tình bật lại) |
| POST | `/restaurants/{id}/menu-items` | admin | Thêm món |
| PUT | `/menu-items/{id}` | admin | Sửa món (không đổi được nhà hàng) |
| PATCH | `/menu-items/{id}/availability` | admin | Bật/tắt còn hàng, body `{"is_available": false}` |
| POST | `/internal/menu-items/lookup` | nội bộ | Order tra cứu tên, giá, trạng thái của tối đa 50 món; trả `items` và `missing_ids` |

Giá là số nguyên VND (1 đến 100.000.000). Service tự kiểm tra role admin, không chỉ dựa vào Gateway.
Dữ liệu mẫu (3 nhà hàng, mỗi nhà hàng 5 món) chỉ được tạo khi bảng `restaurants` còn rỗng.

Ghi chú Windows PowerShell 5.1: lệnh `Invoke-RestMethod`/`Invoke-WebRequest` hiển thị sai tiếng Việt trong phản hồi JSON
(API vẫn trả UTF-8 đúng, kiểm tra bằng `curl.exe` hoặc Swagger). Khi gửi dữ liệu tiếng Việt, nên dùng Swagger tại `http://localhost:8002/docs`.

## Order service (giai đoạn 4)

| Method | Đường dẫn | Quyền | Mô tả |
|---|---|---|---|
| POST | `/orders` | customer | Tạo đơn `PENDING`. `admin` bị 403 |
| GET | `/orders` | customer, admin | Customer xem đơn của mình, admin xem tất cả; lọc `?status=`; mới nhất trước |
| GET | `/orders/{id}` | chủ đơn, admin | Đơn của người khác trả 404 `ORDER_NOT_FOUND` (không lộ đơn có tồn tại) |

| POST | `/orders/{id}/cancel` | chủ đơn | Hủy khi `PENDING`: đóng phiên Stripe trước rồi mới đặt `CANCELLED` |
| POST | `/orders/{id}/pay` | chủ đơn | Lấy lại phiên đang mở hoặc tạo phiên mới (đơn `PENDING` hoặc `PAYMENT_FAILED`) |
| GET | `/orders/{id}/tracking` | chủ đơn, admin | Trạng thái đơn kèm shipment và lịch sử (`shipment` là null nếu chưa có) |
| PATCH | `/internal/orders/{id}/payment-status` | nội bộ | Payment báo `SUCCEEDED`/`FAILED` |
| PATCH | `/internal/orders/{id}/delivery-status` | nội bộ | Delivery báo `DELIVERING`/`DELIVERED` |

`POST /orders` trả `201` kèm `checkout_url` của Stripe. Nếu Payment lỗi sau khi đơn đã lưu: 503 `PAYMENT_UNAVAILABLE`, đơn giữ `PENDING`
và `details.retry` chỉ cách thử lại bằng `POST /orders/{id}/pay`.

Máy trạng thái (Order là nguồn sự thật, mọi callback đều kiểm tra trạng thái hiện tại và bỏ qua nếu không còn hợp lệ, trả `result: "ignored"`):
`PENDING → PAID | PAYMENT_FAILED | CANCELLED`, `PAYMENT_FAILED → PENDING` (thanh toán lại), `PAID → DELIVERING → COMPLETED`. Khi webhook thành công của lần thử lại đến sau một HTTP timeout, Order có thể khôi phục qua `PAYMENT_FAILED → PENDING → PAID` trong một transaction.
Khi đơn thành `PAID`, Order tạo shipment ở tác vụ nền (thử 3 lần, chờ 1s, 2s); thất bại thì đơn giữ `PAID`, ghi log `SHIPMENT_CREATE_FAILED`
và `GET /orders/{id}/tracking` sẽ tự tạo lại. Nếu thông báo `DELIVERING` bị mất, `DELIVERED` đến khi đơn còn `PAID` sẽ đi tiếp qua `DELIVERING` rồi `COMPLETED`.
Hủy đơn lúc khách vừa trả tiền xong: 409 `PAYMENT_ALREADY_COMPLETED`, đơn không bị hủy. Payment không phản hồi: 503, đơn không bị hủy.

Luồng `POST /orders`: kiểm tra dữ liệu, gọi Restaurant `lookup`, kiểm tra món, hỏi Delivery báo giá ship, rồi mới ghi DB trong một transaction.
Mọi lỗi xảy ra **trước** khi ghi nên không để lại đơn dở dang.

| Tình huống | Kết quả |
|---|---|
| Dữ liệu sai (0 món, số lượng ngoài 1-20, món trùng dòng, địa chỉ ngắn) | 422 `VALIDATION_ERROR` |
| Món không tồn tại | 422 `MENU_ITEM_NOT_FOUND` |
| Món của hai nhà hàng | 422 `MIXED_RESTAURANTS` |
| Món hết hàng hoặc nhà hàng ngừng hoạt động | 409 `ITEM_UNAVAILABLE` |
| Tổng đơn vượt `MAX_ORDER_TOTAL` (mặc định 100.000.000đ) | 422 `ORDER_TOTAL_TOO_LARGE` |
| Restaurant hoặc Delivery không phản hồi | 503 `UPSTREAM_UNAVAILABLE`, không tạo đơn |
| Restaurant hoặc Delivery trả dữ liệu lạ | 502 `UPSTREAM_ERROR` / `UPSTREAM_BAD_RESPONSE` |

Giá luôn lấy từ Restaurant và lưu **snapshot** (tên, giá) vào `order_items`; client không đặt được giá, trạng thái, tổng tiền hay `user_id`.
Các lời gọi sang Restaurant và Delivery là truy vấn thuần nên được retry 2 lần (có backoff), giúp chịu được kết nối cũ đã chết sau khi service kia khởi động lại.
Trạng thái và các chuyển hợp lệ nằm ở `services/order/app/domain.py` (có test riêng).

## Payment service (giai đoạn 5)

| Method | Đường dẫn | Quyền | Mô tả |
|---|---|---|---|
| POST | `/internal/payments` | nội bộ | Tạo phiên Stripe Checkout (201), hoặc trả lại phiên `PENDING` còn hạn (200) |
| POST | `/internal/payments/{order_id}/expire` | nội bộ | Hết hạn phiên đang mở khi hủy đơn: `cancelled` / `nothing_to_expire`; 409 nếu đã trả tiền |
| GET | `/payments/order/{order_id}` | chủ đơn, admin | Thanh toán hiện hành của đơn |
| GET | `/internal/payments/{order_id}/current` | nội bộ | Kiểm tra phiên/trạng thái hiện hành trước callback FAILED |
| POST | `/payments/webhook/stripe` | công khai (chữ ký Stripe) | Nhận `checkout.session.completed` và `checkout.session.expired` |
| GET | `/payments/return` | công khai | Trang đích công khai chung; không tiết lộ trạng thái hay sự tồn tại của đơn, **không** đổi trạng thái |

Quy trình thanh toán sau bản sửa: khóa Order trước create/pay/cancel và lưu `current_payment_id`; Payment dùng advisory lock theo `order_id`, unique partial index cho `PENDING`, và lưu tham số Stripe + idempotency key trước cuộc gọi mạng. Nếu Stripe đã thu tiền hoặc chưa xác minh được phiên cũ, không tạo phiên mới. Dấu hủy trong `payment_cancellations` ngăn request tạo phiên đến muộn mở lại đơn đã hủy.

Webhook xác minh chữ ký trên body thô và lưu sự kiện + trạng thái trong một transaction. Sau commit, Payment mới báo Order để tránh vòng khóa giữa hai service. Callback FAILED cũ bị loại, còn callback SUCCEEDED đã xác minh được ghi nhận ngay cả khi bất thường (đơn đã hủy vẫn không đổi, ghi log đối soát). Nếu callback thất bại, Payment trả 500 để Stripe gửi lại. `processed=false` cho phép gửi lại, còn `stripe_event_id` unique chống ghi sự kiện trùng. Callback có thể lặp nhưng Order chỉ áp dụng thay đổi hợp lệ một lần. Xem [FIXES.md](FIXES.md) về trường hợp kết quả Stripe chưa xác định và các test mới.

Cấu hình Stripe (Test Mode) và ngrok:
1. Điền `STRIPE_SECRET_KEY` (`sk_test_...`) vào `.env`. Nếu tài khoản không nhận VND, đặt `PAYMENT_CURRENCY=usd` (quy đổi cố định theo `VND_PER_USD`).
2. Điền `NGROK_AUTHTOKEN`, `NGROK_DOMAIN` (domain tĩnh miễn phí) và `PUBLIC_BASE_URL=https://<NGROK_DOMAIN>` trong `.env`.
3. Chạy `docker compose --profile public up -d --build`. Giao diện ngrok: http://localhost:4040.
4. Trong Stripe Dashboard (Developers, Webhooks) thêm endpoint `https://<NGROK_DOMAIN>/payments/webhook/stripe`, chọn hai sự kiện
   `checkout.session.completed`, `checkout.session.expired`, rồi chép signing secret `whsec_...` vào `STRIPE_WEBHOOK_SECRET` và chạy lại `docker compose up -d payment-service`.
   Khi phát triển có thể dùng `stripe listen --forward-to localhost:8000/payments/webhook/stripe` thay cho ngrok.
5. Checkout dùng thẻ trong Test Mode; TTL mặc định 60 phút, cấu hình `CHECKOUT_TTL_MINUTES` (35–1440). Thẻ test: thành công `4242 4242 4242 4242`, bị từ chối `4000 0000 0000 0002`, hạn thẻ và CVC bất kỳ.

## Delivery service (giai đoạn 4 và 6)

| Method | Đường dẫn | Quyền | Mô tả |
|---|---|---|---|
| POST | `/internal/shipping-fee` | nội bộ | Báo giá ship theo địa chỉ |
| POST | `/internal/shipments` | nội bộ | Tạo shipment cho đơn `PAID`; idempotent theo `order_id` (201 mới, 200 đã có) |
| GET | `/internal/shipments/order/{order_id}` | nội bộ | Trạng thái và lịch sử (404 nếu chưa có) |
| GET | `/shipments` | admin | Danh sách, lọc `?status=`, phân trang |
| PATCH | `/shipments/{id}/status` | admin | `{"status": "...", "note": "..."}` |

Trạng thái chỉ đi tiến đúng từng bước `CREATED → PICKING_UP → DELIVERING → DELIVERED`; nhảy bước hoặc đi lùi trả 409 `INVALID_STATUS_TRANSITION`.
Chỉ `DELIVERING` và `DELIVERED` được báo cho Order (thử 3 lần, 1s, 2s). Báo lỗi hết: shipment vẫn được lưu, phản hồi 200 kèm `"order_sync": "FAILED"`
và log `ORDER_SYNC_FAILED`; admin gửi lại **đúng trạng thái hiện tại** để báo lại (không thêm sự kiện lịch sử).

`POST /internal/shipping-fee` (nội bộ) nhận `{"address": "..."}` và trả `{"distance_km", "shipping_fee"}`.
Khoảng cách giả lập `1 + int(md5(address.strip().lower()), 16) % 10` km (cùng địa chỉ luôn cùng kết quả);
phí = 12.000đ cho 3 km đầu, mỗi km vượt thêm +4.000đ (`SHIPPING_BASE_FEE`, `SHIPPING_BASE_KM`, `SHIPPING_FEE_PER_KM`).
Ví dụ: "19 Nguyen Huu Tho, Quan 7" là 7 km, 28.000đ. Các giá trị mốc được khóa bằng test.

## Giám sát (giai đoạn 8)

Prometheus scrape `/metrics` của 6 service mỗi 5 giây (Status, Targets phải có 6 target `UP`). Grafana tại http://localhost:3000 tự nạp dashboard
**Food Ordering - Overview** (thư mục Food Ordering) gồm 10 panel: trạng thái UP/DOWN, request rate, độ trễ p95, lỗi 5xx, lỗi gọi giữa service,
số đơn đã tạo, đơn theo trạng thái, thanh toán thành công/thất bại, webhook Stripe theo kết quả, lỗi xác thực ở Gateway.
Có sẵn rule cảnh báo `ServiceDown` (`up == 0`).

Metric nghiệp vụ: `orders_created_total`, `order_status_transitions_total{to_status}`, `payments_total{status}`,
`stripe_webhook_events_total{event_type,result}`, `shipments_created_total`, `shipment_status_updates_total{status}`,
`inter_service_call_errors_total{target,reason}`, `gateway_auth_failures_total{reason}`.

Kịch bản demo có dữ liệu thật:
```bash
python scripts/load_demo.py --count 30 --interval 1      # tạo lưu lượng (mỗi vòng: xem menu, tạo đơn, hủy đơn)
docker compose stop payment-service                       # panel UP/DOWN và lỗi gọi giữa service đổi màu
docker compose start payment-service
```

## Tài liệu API

Swagger gộp tại http://localhost:8000/docs (đã bỏ `/internal/*`, thêm nút Authorize để dán JWT). Swagger riêng của từng service ở
http://localhost:8001 đến 8005 `/docs`. Xuất file nộp bằng `scripts/export_openapi.sh` (ra `docs/api/`). Postman: nhập `postman/collection.json`
và `postman/environment.json`, chạy theo thứ tự thư mục (script tự lưu token và id).

## Lưu ý khi đổi cấu hình

- `JWT_SECRET` phải dài ít nhất 32 ký tự và đồng nhất giữa Auth Service và API Gateway. Nên sử dụng khóa ngẫu nhiên có độ dài đủ lớn.
- Khi thay đổi `JWT_SECRET` hoặc `INTERNAL_API_KEY`, cần đồng bộ cấu hình của các service liên quan và tạo lại container ứng dụng. JWT đã cấp bằng khóa cũ không còn hợp lệ.
- Các biến `SEED_*` chỉ được sử dụng để tạo tài khoản mẫu khi bảng `users` còn rỗng. Thay đổi các biến này không tự động cập nhật mật khẩu trong database hiện có.
- Khi cần thay đổi mật khẩu tài khoản đã tồn tại, sử dụng cơ chế băm bcrypt của Auth Service để cập nhật dữ liệu trong một transaction.
- Khi đổi mật khẩu PostgreSQL trên database đã tồn tại, cần cập nhật thông tin xác thực trong PostgreSQL và đồng bộ chuỗi kết nối của service.
- Docker Compose ưu tiên biến môi trường trong phiên shell hơn các giá trị trong file `.env` khi nội suy cấu hình. Kiểm tra các biến ghi đè trước khi tạo lại container.
- Không đưa file `.env`, Stripe API Key, Webhook Signing Secret hoặc JWT Secret thực tế lên GitHub.
- Không sử dụng `docker compose down -v` trên môi trường có dữ liệu cần giữ lại. Lệnh này có thể xóa toàn bộ database volume của hệ thống.

## Kết quả kiểm thử và nghiệm thu

Hệ thống đã được kiểm thử trên môi trường Windows, Docker Compose và PostgreSQL 16.

| Hạng mục | Kết quả |
|---|---|
| API Gateway | 95/95 test passed |
| Auth Service | 32/32 test passed |
| Restaurant Service | 38/38 test passed |
| Order Service | 102/102 test passed |
| Payment Service | 71/71 test passed |
| Delivery Service | 63/63 test passed |
| Tổng số pytest | 401/401 passed |
| PostgreSQL Concurrency Test | 6/6 passed (đã tính trong tổng pytest) |
| Kiểm thử nghiệp vụ | 6/6 phase passed |
| Docker Compose | 13 container hoạt động |
| Public API Test | 6/6 passed |
| End-to-end localhost | PASS |
| End-to-end qua ngrok | PASS |
| Stripe Checkout Test Mode | PASS |
| Stripe Webhook công khai | PASS |
| Prometheus Targets | 6/6 UP |
| Grafana Dashboard | Hoạt động |
| Prometheus ServiceDown Alert | Đã nạp, health = ok |

Các kết quả pytest và kiểm thử theo phase được ghi nhận trước khi cập nhật cấu hình bảo mật cuối cùng. Kiểm thử End-to-end qua ngrok được thực hiện sau khi cập nhật cấu hình.

Các kết quả trên phản ánh phạm vi kiểm thử của đồ án, không phải chứng nhận hệ thống production-ready.

## Triển khai ngrok trên Windows

Ngoài tùy chọn triển khai ngrok bằng Docker Compose, có thể sử dụng ngrok CLI trực tiếp trên Windows:

```powershell
ngrok http 8000
```

Sau khi nhận địa chỉ HTTPS công khai:

1. Cập nhật `PUBLIC_BASE_URL` trong `.env`.
2. Đăng ký Stripe Webhook Endpoint tại đường dẫn `/payments/webhook/stripe` trên domain ngrok.
3. Chọn hai sự kiện `checkout.session.completed` và `checkout.session.expired`.
4. Cập nhật `STRIPE_WEBHOOK_SECRET` bằng Signing Secret của endpoint.
5. Dừng Stripe CLI Listener nếu đang sử dụng.
6. Tạo lại Payment Service để nạp cấu hình:

```powershell
docker compose up -d --no-deps --force-recreate payment-service
```

7. Truy cập Swagger UI thông qua đường dẫn `/docs` trên domain ngrok.

Chỉ sử dụng Stripe Test Mode. Thay đổi mật khẩu tài khoản mặc định và tạo các khóa bảo mật mạnh trước khi công khai hệ thống.

## Bảo mật cấu hình

File `.env.example` chỉ chứa cấu trúc cấu hình mẫu. Người triển khai cần sao chép thành `.env` và tự cung cấp các mật khẩu, khóa bảo mật và thông tin tích hợp cần thiết.

Không commit file `.env` hoặc bất kỳ thông tin xác thực thực tế nào lên GitHub.

Không sử dụng `docker compose down -v` trên môi trường có dữ liệu cần bảo toàn.