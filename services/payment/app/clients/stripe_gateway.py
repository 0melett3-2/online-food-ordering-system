"""Lớp bọc mỏng quanh SDK Stripe: nghiệp vụ chỉ làm việc với các kiểu đơn giản ở đây,
nên test thay bằng đối tượng giả mà không cần mạng."""
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import lru_cache

import stripe

from app.config import get_settings
from app.errors import BadGatewayError

logger = logging.getLogger(__name__)


@dataclass
class CheckoutSession:
    id: str
    url: str | None
    expires_at: datetime | None
    status: str          # open, complete, expired
    payment_status: str  # paid, unpaid, no_payment_required


class SessionNotOpen(Exception):
    """Phiên không còn ở trạng thái open (đã thanh toán hoặc đã hết hạn)."""


class SignatureError(Exception):
    """Chữ ký webhook không hợp lệ."""


def _to_session(obj) -> CheckoutSession:
    if hasattr(obj, "to_dict"):
        obj = obj.to_dict()
    expires = obj.get("expires_at") if hasattr(obj, "get") else None
    return CheckoutSession(
        id=obj["id"],
        url=obj.get("url"),
        expires_at=datetime.fromtimestamp(expires, tz=timezone.utc) if expires else None,
        status=obj.get("status") or "open",
        payment_status=obj.get("payment_status") or "unpaid",
    )


class StripeGateway:
    def __init__(self, secret_key: str, webhook_secret: str) -> None:
        self._client = stripe.StripeClient(
            secret_key, max_network_retries=1, http_client=stripe.RequestsClient(timeout=5)
        )
        self._webhook_secret = webhook_secret

    def create_session(
        self,
        *,
        order_id: int,
        payment_id: int,
        unit_amount: int,
        currency: str,
        success_url: str,
        cancel_url: str,
        expires_at: int,
        idempotency_key: str,
    ) -> CheckoutSession:
        try:
            session = self._client.v1.checkout.sessions.create(
                params={
                    "mode": "payment",
                    "allowed_payment_method_types": ["card"],
                    "line_items": [
                        {
                            "quantity": 1,
                            "price_data": {
                                "currency": currency,
                                "unit_amount": unit_amount,
                                "product_data": {"name": f"Đơn hàng #{order_id}"},
                            },
                        }
                    ],
                    "success_url": success_url,
                    "cancel_url": cancel_url,
                    "client_reference_id": str(order_id),
                    "metadata": {"order_id": str(order_id), "payment_id": str(payment_id),
                                 "attempt_key": idempotency_key},
                    "expires_at": expires_at,
                },
                options={"idempotency_key": idempotency_key},
            )
        except stripe.StripeError as exc:
            logger.error("Stripe tạo phiên thất bại: %s", type(exc).__name__)
            raise BadGatewayError("Stripe trả lỗi khi tạo phiên", code="STRIPE_ERROR") from None
        return _to_session(session)

    def expire_session(self, session_id: str) -> None:
        try:
            self._client.v1.checkout.sessions.expire(session_id)
        except stripe.InvalidRequestError:
            raise SessionNotOpen from None
        except stripe.StripeError as exc:
            logger.error("Stripe hết hạn phiên thất bại: %s", type(exc).__name__)
            raise BadGatewayError("Stripe trả lỗi khi hết hạn phiên", code="STRIPE_ERROR") from None

    def retrieve_session(self, session_id: str) -> CheckoutSession:
        try:
            return _to_session(self._client.v1.checkout.sessions.retrieve(session_id))
        except stripe.StripeError as exc:
            logger.error("Stripe đọc phiên thất bại: %s", type(exc).__name__)
            raise BadGatewayError("Stripe trả lỗi khi đọc phiên", code="STRIPE_ERROR") from None

    def verify_webhook(self, payload: bytes, signature: str | None) -> None:
        """Ném SignatureError nếu sai chữ ký; payload phải là bytes thô nguyên vẹn."""
        if not signature or not self._webhook_secret:
            raise SignatureError
        try:
            stripe.WebhookSignature.verify_header(
                payload.decode("utf-8"), signature, self._webhook_secret, tolerance=300
            )
        except (stripe.SignatureVerificationError, UnicodeDecodeError):
            raise SignatureError from None


@lru_cache
def get_stripe_gateway() -> StripeGateway:
    settings = get_settings()
    return StripeGateway(settings.stripe_secret_key, settings.stripe_webhook_secret)
