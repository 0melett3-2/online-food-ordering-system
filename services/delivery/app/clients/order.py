"""Client gọi Order Service để báo tiến độ giao hàng."""
import logging
import time
from functools import lru_cache

from app.clients.base import ServiceClient
from app.config import get_settings
from app.errors import AppError

logger = logging.getLogger(__name__)


class OrderClient:
    def __init__(self, client: ServiceClient) -> None:
        self._client = client

    def report_delivery(self, order_id: int, status: str) -> bool:
        """Báo DELIVERING/DELIVERED, thử tối đa N lần với thời gian chờ tăng gấp đôi.

        Order bỏ qua chuyển trạng thái không còn hợp lệ nên gọi lặp là an toàn.
        """
        settings = get_settings()
        delay = settings.order_callback_backoff
        for attempt in range(1, settings.order_callback_attempts + 1):
            try:
                response = self._client.request(
                    "PATCH", f"/internal/orders/{order_id}/delivery-status",
                    json={"status": status}, retries=0,
                )
                if response.status_code == 200:
                    return True
                logger.warning("Order trả %s cho đơn %s", response.status_code, order_id)
            except AppError as exc:
                logger.warning("Báo Order thất bại (lần %s): %s", attempt, exc.code)
            if attempt < settings.order_callback_attempts:
                time.sleep(delay)
                delay *= 2
        logger.error("ORDER_SYNC_FAILED order_id=%s status=%s", order_id, status)
        return False


@lru_cache
def get_order_client() -> OrderClient:
    return OrderClient(ServiceClient("order", get_settings().order_url))
