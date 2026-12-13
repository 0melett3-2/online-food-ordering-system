"""Endpoint chỉ dành cho gọi giữa các service (Gateway chặn /internal/*)."""
from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.clients.stripe_gateway import StripeGateway, get_stripe_gateway
from app.config import Settings, get_settings
from app.database import get_db
from app.deps import verify_internal_key
from app.schemas import CreatePaymentRequest, CurrentPaymentOut, ExpireOut, PaymentSessionOut
from app.services import payments

router = APIRouter(
    prefix="/internal",
    tags=["internal"],
    dependencies=[Depends(verify_internal_key)],
)


@router.get("/ping")
def ping() -> dict:
    return {"pong": True, "service": get_settings().service_name}


@router.post("/payments", response_model=PaymentSessionOut, status_code=201)
def create_payment(
    body: CreatePaymentRequest,
    response: Response,
    db: Session = Depends(get_db),
    stripe: StripeGateway = Depends(get_stripe_gateway),
    settings: Settings = Depends(get_settings),
) -> PaymentSessionOut:
    """Tạo phiên Stripe Checkout; nếu đang có phiên PENDING còn hạn thì trả lại (200)."""
    payment, created = payments.create_payment(
        db, order_id=body.order_id, user_id=body.user_id, amount=body.amount,
        stripe=stripe, settings=settings,
    )
    if not created:
        response.status_code = 200
    return PaymentSessionOut(
        payment_id=payment.id, status=payment.status,
        checkout_url=payment.checkout_url, expires_at=payment.expires_at,
    )


@router.post("/payments/{order_id}/expire", response_model=ExpireOut)
def expire_payment(
    order_id: int,
    db: Session = Depends(get_db),
    stripe: StripeGateway = Depends(get_stripe_gateway),
) -> ExpireOut:
    """Order hủy đơn: đóng phiên đang mở. 409 nếu khách vừa thanh toán xong."""
    return ExpireOut(result=payments.expire_for_order(db, order_id, stripe))


@router.get("/payments/{order_id}/current", response_model=CurrentPaymentOut)
def current_payment(order_id: int, db: Session = Depends(get_db)) -> CurrentPaymentOut:
    """Authoritative snapshot for Order's FAILED callback; never calls Order in return."""
    payment_id, status = payments.current_payment_status(db, order_id)
    return CurrentPaymentOut(payment_id=payment_id, status=status)
