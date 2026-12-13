"""Endpoint nghiệp vụ công khai của Payment (qua Gateway)."""
from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.clients.order import OrderClient, get_order_client
from app.clients.stripe_gateway import StripeGateway, get_stripe_gateway
from app.database import get_db
from app.deps import CurrentUser, get_current_user
from app.schemas import PaymentOut
from app.services import payments

router = APIRouter(tags=["payments"])

_PAGE = """<!doctype html><html lang="vi"><head><meta charset="utf-8">
<title>Trở về từ Stripe</title></head>
<body style="font-family:sans-serif;max-width:480px;margin:3rem auto">
<h2>Đã trở về từ trang thanh toán</h2>
<p>Trang này không xác nhận giao dịch. Vui lòng đăng nhập và kiểm tra trạng thái đơn hàng qua API.</p>
</body></html>"""


@router.get("/payments/order/{order_id}", response_model=PaymentOut)
def get_payment_of_order(
    order_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Trạng thái thanh toán hiện hành của đơn (chủ đơn hoặc admin)."""
    return payments.get_for_order(db, user, order_id)


@router.post("/payments/webhook/stripe", include_in_schema=True)
async def stripe_webhook(
    request: Request,
    db: Session = Depends(get_db),
    stripe: StripeGateway = Depends(get_stripe_gateway),
    order: OrderClient = Depends(get_order_client),
) -> JSONResponse:
    """Nhận sự kiện Stripe. Chữ ký được xác minh trên body thô nguyên vẹn."""
    payload = await request.body()
    signature = request.headers.get("stripe-signature")
    # Xử lý đồng bộ (DB, HTTP) nên chạy trong threadpool để không chặn event loop.
    status_code, body = await run_in_threadpool(
        payments.handle_webhook, db, payload, signature, stripe=stripe, order=order
    )
    return JSONResponse(status_code=status_code, content=body)


@router.get("/payments/return", response_class=HTMLResponse)
def payment_return(
    order_id: int = Query(gt=0),
    session_id: str | None = Query(default=None, max_length=255),
    cancelled: int = Query(default=0),
) -> HTMLResponse:
    """Public landing page: no database lookup, no status or existence disclosure."""
    return HTMLResponse(_PAGE, headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})
