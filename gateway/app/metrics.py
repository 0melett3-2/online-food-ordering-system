from fastapi import FastAPI
from prometheus_client import Counter
from prometheus_fastapi_instrumentator import Instrumentator

UPSTREAM_REQUESTS = Counter(
    "gateway_upstream_requests_total",
    "Số request Gateway chuyển tiếp, theo service và mã trạng thái",
    ["service", "status"],
)
UPSTREAM_ERRORS = Counter(
    "gateway_upstream_errors_total",
    "Số lần Gateway không gọi được service phía dưới",
    ["service", "reason"],
)

AUTH_FAILURES = Counter(
    "gateway_auth_failures_total",
    "Số request bị Gateway từ chối vì xác thực hoặc phân quyền",
    ["reason"],  # missing, invalid, expired, forbidden
)


def setup_metrics(app: FastAPI) -> None:
    # Chỉ gắn middleware đo HTTP. Route /metrics tự viết trong main.py
    # để chặn truy cập từ Internet.
    Instrumentator(
        should_group_status_codes=False,
        excluded_handlers=["/metrics", "/health", "/ready"],
    ).instrument(app)
