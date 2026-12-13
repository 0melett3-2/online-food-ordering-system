"""Endpoint chỉ dành cho gọi giữa các service (Gateway chặn /internal/*)."""
from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.deps import verify_internal_key
from app.schemas import CreateShipmentRequest, ShipmentOut, ShippingFeeRequest, ShippingFeeResponse
from app.services import shipments, shipping

router = APIRouter(
    prefix="/internal",
    tags=["internal"],
    dependencies=[Depends(verify_internal_key)],
)


@router.get("/ping")
def ping() -> dict:
    return {"pong": True, "service": get_settings().service_name}


@router.post("/shipping-fee", response_model=ShippingFeeResponse)
def quote_shipping_fee(body: ShippingFeeRequest) -> ShippingFeeResponse:
    """Order báo giá ship theo địa chỉ giao hàng lúc tạo đơn."""
    settings = get_settings()
    km = shipping.distance_km(body.address)
    fee = shipping.shipping_fee(
        km,
        base_fee=settings.shipping_base_fee,
        base_km=settings.shipping_base_km,
        fee_per_km=settings.shipping_fee_per_km,
    )
    return ShippingFeeResponse(distance_km=km, shipping_fee=fee)


@router.post("/shipments", response_model=ShipmentOut, status_code=201)
def create_shipment(
    body: CreateShipmentRequest, response: Response, db: Session = Depends(get_db)
) -> ShipmentOut:
    """Order tạo shipment cho đơn PAID. Idempotent: đã có thì trả lại shipment cũ (200)."""
    shipment, created = shipments.create_shipment(db, body.order_id, body.address, get_settings())
    if not created:
        response.status_code = 200
    return shipment


@router.get("/shipments/order/{order_id}", response_model=ShipmentOut)
def get_shipment_of_order(order_id: int, db: Session = Depends(get_db)) -> ShipmentOut:
    """Trạng thái và lịch sử giao hàng của một đơn (404 nếu chưa có shipment)."""
    return shipments.get_by_order(db, order_id)
