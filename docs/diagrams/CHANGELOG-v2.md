# Những điểm đã sửa — v2.0

## Nội dung kỹ thuật

1. **01:** bổ sung actor/boundary, làm rõ Customer chỉ thao tác đơn mình và Admin không tạo/pay/cancel hộ. Ghi rõ các association chung được giản lược.
2. **02/02b:** tách điểm vào và DB khỏi lời gọi REST nội bộ; sửa chiều callback, thêm API current, phân biệt Stripe SDK với Gateway.
3. **03–07:** chuẩn hóa đủ 71 cột/10 bảng theo models; đưa chú giải trực tiếp lên hình; phân biệt REF/FK, nullable, cascade, unique index một PENDING; tách cancellation fence khỏi payment_events.
4. **08:** làm rõ Auth cấp JWT và Gateway tự xác minh; không vẽ Auth được gọi trên mọi request.
5. **09/09b:** thêm các điểm commit, snapshot, reservation và idempotency; phân biệt lỗi trước lưu đơn và lỗi Payment sau lưu.
6. **10/10b/10c:** bỏ thứ tự giả giữa redirect và webhook, tách background shipment, thể hiện commit trước callback và event retry khi thiếu ACK.
7. **11/11b:** phân biệt dùng lại phiên với tạo attempt mới; expired cũ không làm hỏng attempt mới; SUCCEEDED không bị expired ghi đè.
8. **12/12b:** hủy Stripe an toàn trước hủy Order; fence tồn tại cả khi chưa có payment; paid/unknown không được xác nhận hủy.
9. **13/13b:** commit Shipment trước callback; order_sync FAILED không rollback Shipment; resend không thêm event; chỉ PAID thiếu Shipment mới được tạo bù.
10. **14–16:** làm rõ các bước phục hồi hợp lệ; Payment state là một attempt; Shipment DELIVERED có hành vi nội bộ đồng bộ lại, không dùng UML final có self-loop.
11. **17:** đúng 13 container mặc định, 7 volumes, cổng host/container, ngrok CLI ngoài Docker và tùy chọn profile public 14 container; đúng chiều scrape/query.
12. **18:** tách ServiceClient/HTTPX và StripeGateway/SDK, tách nhánh OpenAPI; ghi rõ public identity headers khác khóa internal API.

## Trình bày và sử dụng

- Giữ tên 18 hình gốc, thêm 7 hình chi tiết có hậu tố b/c.
- Cùng hệ màu, font DejaVu Sans, nền trắng; trạng thái, bảng, field và route giữ nguyên identifier trong code.
- Mỗi sequence có tối đa 5 participant. Bản report-pages chia theo cả message và giữ điều kiện nhánh, không cắt ảnh giữa dòng chữ.
- Mỗi hình có SVG, PNG 300 dpi và PDF. Kèm nguồn DOT/JSON và script dựng lại.
- Tài liệu căn cứ pin một commit cụ thể; không suy luận thêm frontend, broker, refund hoặc shipper thật.
