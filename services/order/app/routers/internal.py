"""Endpoint chỉ dành cho gọi giữa các service (Gateway chặn /internal/*)."""
from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy.orm import Session

from app.clients.delivery import DeliveryClient, get_delivery_client
from app.clients.payment import PaymentClient, get_payment_client
from app.config import Settings, get_settings
from app.database import get_db
from app.deps import verify_internal_key
from app.schemas import DeliveryStatusIn, PaymentStatusIn, StatusChangeOut
from app.services import orders

router = APIRouter(
    prefix="/internal",
    tags=["internal"],
    dependencies=[Depends(verify_internal_key)],
)


@router.get("/ping")
def ping() -> dict:
    return {"pong": True, "service": get_settings().service_name}


@router.patch("/orders/{order_id}/payment-status", response_model=StatusChangeOut)
def payment_status(
    order_id: int,
    body: PaymentStatusIn,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    delivery: DeliveryClient = Depends(get_delivery_client),
    payment: PaymentClient = Depends(get_payment_client),
    settings: Settings = Depends(get_settings),
) -> StatusChangeOut:
    """Payment báo SUCCEEDED/FAILED. Đơn thành PAID thì tạo shipment ở tác vụ nền."""
    order, result = orders.apply_payment_status(db, order_id, body.status, body.payment_id, payment)
    if result == "updated" and body.status == "SUCCEEDED":
        background.add_task(
            orders.create_shipment_with_retry, delivery, order.id, order.delivery_address, settings
        )
    return StatusChangeOut(order_status=order.status, result=result)


@router.patch("/orders/{order_id}/delivery-status", response_model=StatusChangeOut)
def delivery_status(
    order_id: int, body: DeliveryStatusIn, db: Session = Depends(get_db)
) -> StatusChangeOut:
    """Delivery báo DELIVERING hoặc DELIVERED."""
    order, result = orders.apply_delivery_status(db, order_id, body.status)
    return StatusChangeOut(order_status=order.status, result=result)
