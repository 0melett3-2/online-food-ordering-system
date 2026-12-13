"""Client gọi Payment Service."""
from datetime import datetime
from functools import lru_cache

from pydantic import BaseModel

from app.clients.base import ServiceClient, parse_response
from app.config import get_settings
from app.errors import ConflictError


class PaymentSession(BaseModel):
    payment_id: int
    status: str
    checkout_url: str | None
    expires_at: datetime | None


class CurrentPayment(BaseModel):
    payment_id: int | None
    status: str | None


class ExpireResult(BaseModel):
    result: str  # cancelled | nothing_to_expire


def _raise_if_paid(response) -> None:
    if response.status_code == 409:
        try:
            code = response.json().get("code", "PAYMENT_ALREADY_COMPLETED")
        except (ValueError, AttributeError):
            code = "PAYMENT_ALREADY_COMPLETED"
        if code == "PAYMENT_ORDER_CANCELLED":
            raise ConflictError("Đơn đang được hủy; hãy thử lại thao tác hủy", code=code)
        if code == "PAYMENT_ALREADY_COMPLETED":
            raise ConflictError("Đơn hàng đã được thanh toán", code=code)
        raise ConflictError("Thông tin thanh toán không nhất quán", code=code)


class PaymentClient:
    def __init__(self, client: ServiceClient) -> None:
        self._client = client

    def create(self, order_id: int, user_id: int, amount: int) -> PaymentSession:
        # Payment trả lại phiên cũ nếu còn hạn nên gọi lặp an toàn, nhưng không retry tự động:
        # khi lỗi, khách dùng POST /orders/{id}/pay để thử lại.
        response = self._client.request(
            "POST", "/internal/payments",
            json={"order_id": order_id, "user_id": user_id, "amount": amount},
        )
        _raise_if_paid(response)
        return parse_response(response, PaymentSession, "payment", expected=response.status_code
                              if response.status_code in (200, 201) else 201)

    def current(self, order_id: int) -> CurrentPayment:
        response = self._client.request("GET", f"/internal/payments/{order_id}/current", retries=0)
        return parse_response(response, CurrentPayment, "payment")

    def expire(self, order_id: int) -> ExpireResult:
        response = self._client.request("POST", f"/internal/payments/{order_id}/expire")
        _raise_if_paid(response)
        return parse_response(response, ExpireResult, "payment")


@lru_cache
def get_payment_client() -> PaymentClient:
    return PaymentClient(ServiceClient("payment", get_settings().payment_url))
