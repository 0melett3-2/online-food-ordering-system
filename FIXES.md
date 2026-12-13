# Bản sửa Payment Reliability & Order Consistency

Bản này dựa trên `Project1.zip`. Giữ nguyên API Gateway, 5 service, 5 PostgreSQL, REST, Docker Compose, Stripe Test Mode, Prometheus/Grafana và bốn nghiệp vụ cốt lõi. Không thêm frontend, message broker hoặc hoàn tiền.

## 1. Các lỗi đã xử lý ở mã nguồn

| Vấn đề | Thay đổi |
|---|---|
| Phiên đã thanh toán nhưng webhook chưa tới, hoặc Stripe không phản hồi | Kiểm tra trạng thái thực tế trên Stripe, chỉ thay thế phiên xác nhận expired/unpaid. Nếu complete/paid thì 409; trạng thái không xác định thì chặn tạo mới. |
| Hai lần thanh toán đồng thời | Advisory lock cấp transaction theo order_id, unique partial index `uq_payment_pending_order`, lưu định danh lần thử và toàn bộ tham số trước khi gọi Stripe. |
| Stripe tạo session thành công nhưng request timeout | Retry với cùng idempotency key và tham số. Webhook có metadata attempt_key khớp có thể phục hồi session chưa kịp lưu. |
| Hủy đơn và /pay chạy cùng lúc | Khóa dòng Order trước kiểm tra trạng thái và gọi Payment; khóa Payment theo order_id; thêm cancellation fence tồn tại cả khi chưa có Payment. |
| SQLAlchemy trả đối tượng cũ từ identity map | Dùng populate_existing=True khi SELECT FOR UPDATE. |
| Callback FAILED cũ làm hỏng lần thanh toán mới | Lưu `orders.current_payment_id`; kiểm tra snapshot hiện hành qua internal GET trước khi áp dụng FAILED. |
| Callback thành công đến sớm/trễ; webhook gửi lại | Ghi nhận SUCCEEDED đã xác minh kể cả khi Order chưa lưu ID, retry khi Order không phản hồi, ghi cảnh báo nếu đơn đã hủy hoặc nhiều lần thành công. Chỉ áp dụng trạng thái/khởi tạo shipment một lần ở Order. |
| Lộ trạng thái qua Payment Return | Trang công khai chung, không đọc DB; người dùng xem trạng thái qua API có xác thực. |
| Gateway metrics có thể truy cập trực tiếp | Token riêng, secret file cho Prometheus, Gateway/Grafana bind loopback ở host. |
| Stripe TTL quá sát giới hạn | Mặc định 60 phút, cấu hình 35–1440 phút; giới hạn kết nối SDK, thẻ Test Mode. |
| Unit test có thể vô tình drop DB thật | Cố định SQLite in-memory trong conftest; PostgreSQL concurrency test chỉ chạy khi có TEST_POSTGRES_URL và dùng schema riêng. |
| File cấu hình bí mật | Không đóng gói .env. |
| Dashboard đặt tên metric sai | Đổi tên số lượt chuyển trạng thái và tốc độ lỗi 5xx theo ý nghĩa thực tế. |

### Quy tắc khóa và dữ liệu

Order giữ row lock trong thời gian gọi Payment (timeout HTTP giới hạn). Payment giữ advisory lock khi kiểm tra/tạo/đóng phiên. Payment phải commit trước khi gọi callback về Order; endpoint đọc snapshot chỉ đọc Payment và không gọi ngược Order. Cả hai đặt lock_timeout PostgreSQL 4 giây, khi tranh chấp trả 503 để retry. Đây là lựa chọn đơn giản cho đồ án, không phải giao dịch phân tán ACID.

Thay đổi ERD:

- `order_db.orders.current_payment_id BIGINT NULL`: tham chiếu logic, không foreign key chéo database.
- `payment_db.payments.stripe_create_params TEXT NULL`: JSON chứa các tham số Checkout cố định và idempotency key; không chứa Stripe secret key. Dùng để phục hồi attempt chưa rõ kết quả.
- Partial unique index trên `payments(order_id)` khi `status = 'PENDING'`.
- `payment_db.payment_cancellations(order_id BIGINT PRIMARY KEY, created_at TIMESTAMPTZ NOT NULL)`: chặn request tạo phiên đến trễ sau khi hủy.
- `GET /internal/payments/{order_id}/current`: API nội bộ mới (X-Internal-Key, Gateway chặn). Public API và các trạng thái chính giữ nguyên.

## 2. Cách nâng cấp trên máy Windows

1. Giải nén ZIP vào thư mục riêng. Giữ nguyên bản cũ để có thể so sánh. Không chép .env vào Git hoặc ZIP nộp bài.
2. Nếu đang chạy hệ thống cũ, dừng các service ứng dụng và sao lưu dữ liệu PostgreSQL/volume trước khi nâng cấp. Dùng `docker compose stop` ở thư mục cũ; không chạy `docker compose down -v` nếu còn dữ liệu cần giữ.
3. Sao chép `.env` riêng từ máy của bạn sang thư mục mới (hoặc Copy-Item .env.example .env nếu chạy mới). Giữ đúng mật khẩu DB của volume cũ, cấu hình Stripe/ngrok Test Mode.
4. Sinh token mới: `python -c "import secrets; print(secrets.token_urlsafe(32))"`. Dán vào `METRICS_TOKEN=` trong `.env`. Có thể thêm `CHECKOUT_TTL_MINUTES=60` hoặc dùng mặc định.
5. Trong thư mục `food-ordering` chạy `docker compose up -d --build` rồi `docker compose ps`. Tên Compose project không đổi, có thể sử dụng volume cũ. Với ngrok container, chạy `docker compose --profile public up -d --build` sau khi điền cấu hình. Dùng Docker Compose V2 hiện hành và Linux containers.
6. Order và Payment chạy migration bổ sung cột/index khi khởi động; bảng cancellation được `create_all()` tạo. Migration không xóa dữ liệu. Nếu phát hiện nhiều PENDING cũ cho một order, Payment không khởi động: cần đối chiếu các Stripe session trong Dashboard rồi xử lý dữ liệu có căn cứ (không tự động xóa hoặc đánh dấu hủy). Nếu từng mô phỏng webhook bằng script, hãy dùng bộ dữ liệu demo mới hoặc đối soát lịch sử đó trước khi demo thật.
7. Mở `http://localhost:8000/docs`, kiểm tra `http://127.0.0.1:9090/targets` (6 target UP), và `http://localhost:3000`. Gateway metrics với token đúng trả 200; không token trả 404.

Nếu muốn test sạch hoàn toàn mà vẫn giữ volume cũ: dừng Compose cũ rồi chạy `docker compose -p food-ordering-fixed up -d --build` tại bản mới. Dùng `-p food-ordering-fixed` cho mọi lệnh quản lý bản mới. Không chạy hai project cùng lúc trên cùng host ports.

## 3. Kiểm thử

Chạy từ từng thư mục ứng dụng riêng (mỗi service có package `app`, không chạy pytest chung ở repo root). Ví dụ PowerShell cho Payment:

```powershell
cd services/payment
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

Lặp với `services/order`, `services/auth`, `services/restaurant`, `services/delivery` và `gateway`. Test thường không gọi Stripe thật; các test chữ ký sử dụng SDK Stripe cục bộ. Để chạy 6 ca đồng thời PostgreSQL (4 Payment, 2 Order), tạo một DB kiểm thử PostgreSQL độc lập có quyền CREATE SCHEMA. Không dùng DB ứng dụng thực tế.

Ví dụ: với Docker Desktop đã cài, khởi chạy PostgreSQL test tạm ở cổng riêng (mật khẩu chỉ là ví dụ cho local test):

```powershell
docker run --rm -d --name food-regression-db -e POSTGRES_PASSWORD=localtest -e POSTGRES_DB=regression -p 127.0.0.1:55432:5432 postgres:16-alpine
docker exec food-regression-db pg_isready -U postgres -d regression
$env:TEST_POSTGRES_URL = "postgresql+psycopg2://postgres:localtest@127.0.0.1:55432/regression"
# Chạy trong virtualenv của mỗi service, tại services/payment và services/order lần lượt:
python -m pytest -q tests/test_postgres_concurrency.py
# Sau khi đã chạy ở cả hai service:
Remove-Item Env:TEST_POSTGRES_URL
docker stop food-regression-db
```

Các test tạo schema có tên ngẫu nhiên và dọn riêng schema của chúng. Không đụng đến volume của hệ thống. Nếu không đặt TEST_POSTGRES_URL thì 6 test này sẽ skip.

### Kết quả kiểm tra của bản sửa

Môi trường dùng để chỉnh sửa không có Docker/PostgreSQL server, thiếu Stripe SDK, bcrypt và prometheus-fastapi-instrumentator. Sử dụng SQLite và FakeStripe/FakeOrder của dự án, với shim import/metrics tối thiểu nằm ngoài ZIP. Không đưa shim vào dự án.

| Service | Passed (mô phỏng) | Skip PostgreSQL | Deselect do thiếu SDK/HTTP instrumentation |
|---|---:|---:|---:|
| Gateway | 95 | 0 | 0 |
| Restaurant | 37 | 0 | 1 |
| Order | 99 | 2 | 1 |
| Payment | 64 | 4 | 3 |
| Delivery | 62 | 0 | 1 |
| Tổng | 357 | 6 | 6 |

Auth chưa chạy được do thiếu bcrypt. Compile Python và parse JSON/YAML đạt. Test thật về lock PostgreSQL, Stripe SDK, chữ ký, Stripe Checkout, Docker, ngrok và metrics Prometheus/Grafana **chưa được xác nhận** ở đây. Không coi 357 passed là chứng minh E2E hoặc đảm bảo hết lỗi.

### Chạy demo thật trước khi nộp

- Chạy các unit test với dependency gốc, test concurrency PostgreSQL và các script phase1–phase6. Script phase5/6 có webhook giả lập; chỉ dùng với dữ liệu demo độc lập và Stripe Test Mode, không coi là giao dịch thật.
- Tạo đơn qua Gateway, thanh toán bằng thẻ test trên trang Stripe Checkout, xác minh webhook Stripe thật đi qua ngrok, đơn PAID, đúng một shipment.
- Thử gọi /pay đồng thời hoặc ngay sau thanh toán; kiểm tra chỉ có một session mở/không tạo lại khi đã paid. Thử hủy và thanh toán lại đồng thời, và resend webhook từ Stripe Dashboard.
- Dừng Order Service khi webhook tới, bật lại và resend; kiểm tra đơn PAID và shipment không trùng.
- Đảm bảo 6 Prometheus targets UP, Grafana có dữ liệu thực, quyền metrics và Payment Return đúng.

## 4. Giới hạn có chủ đích

Nếu request tạo Checkout đã gửi đi mà Stripe không xác minh được kết quả, hệ thống giữ attempt PENDING, không tự sinh key khác. Trong vòng 23 giờ có thể thử lại cùng key/tham số. Stripe có thể từ chối tham số hết hạn cũ hoặc trả lỗi đã cache; sau ngưỡng an toàn hoặc nếu không xác minh được, cần đối soát trên Stripe Dashboard trước khi sửa attempt. Không tự động xóa hay tạo lại phiên trong tình trạng mơ hồ. Với webhook SUCCEEDED muộn sau khi đơn CANCELLED, Payment ghi nhận khoản tiền và log cảnh báo, Order vẫn CANCELLED; không tự hoàn tiền vì ngoài phạm vi. Cần xử lý tay các bất thường thật và kiểm tra lịch sử cũ trước khi nâng cấp. BackgroundTasks không phải hàng đợi bền vững; tracking self-heal vẫn được giữ.

Cập nhật báo cáo SAD/ERD/API theo mục 1 sau khi chạy kiểm thử thực tế. Không có thay đổi sang kiến trúc mới.
