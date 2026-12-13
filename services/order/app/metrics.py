"""Metrics Prometheus: HTTP tự động và vài metric dùng chung."""
from fastapi import FastAPI
from prometheus_client import Counter
from prometheus_fastapi_instrumentator import Instrumentator

# Đếm lỗi khi gọi service khác (dùng trong clients/base.py).
INTER_SERVICE_ERRORS = Counter(
    "inter_service_call_errors_total",
    "Số lần gọi service khác bị lỗi",
    ["target", "reason"],
)

ORDERS_CREATED = Counter("orders_created_total", "Số đơn hàng đã tạo")
ORDER_TRANSITIONS = Counter(
    "order_status_transitions_total",
    "Số lần đơn hàng chuyển sang một trạng thái",
    ["to_status"],
)


def setup_metrics(app: FastAPI) -> None:
    Instrumentator(
        should_group_status_codes=False,  # giữ mã chính xác (500, 503) để truy vấn 5xx
        excluded_handlers=["/metrics", "/health", "/ready"],
    ).instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)
