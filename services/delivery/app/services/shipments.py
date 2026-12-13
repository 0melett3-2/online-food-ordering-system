"""Logic giao hàng, không phụ thuộc FastAPI."""
import logging

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.clients.order import OrderClient
from app.config import Settings
from app.domain import NOTIFY_ORDER, ShipmentStatus, can_advance
from app.errors import ConflictError, NotFoundError
from app.metrics import SHIPMENT_STATUS_UPDATES, SHIPMENTS_CREATED
from app.models import Shipment, ShipmentEvent
from app.schemas import PageParams
from app.services import shipping

logger = logging.getLogger(__name__)


def create_shipment(db: Session, order_id: int, address: str, settings: Settings) -> tuple[Shipment, bool]:
    """Tạo shipment cho đơn đã PAID. Idempotent theo order_id: gọi lặp trả lại shipment cũ."""
    existing = db.scalars(select(Shipment).where(Shipment.order_id == order_id)).first()
    if existing is not None:
        return existing, False

    # Khoảng cách tính xác định theo địa chỉ nên khớp với báo giá lúc tạo đơn.
    km = shipping.distance_km(address)
    shipment = Shipment(
        order_id=order_id, address=address, distance_km=km,
        shipping_fee=shipping.shipping_fee(
            km, base_fee=settings.shipping_base_fee, base_km=settings.shipping_base_km,
            fee_per_km=settings.shipping_fee_per_km,
        ),
        status=ShipmentStatus.CREATED.value,
        events=[ShipmentEvent(status=ShipmentStatus.CREATED.value)],
    )
    db.add(shipment)
    try:
        db.commit()
    except IntegrityError:  # hai yêu cầu tạo cùng lúc: UNIQUE(order_id) chặn bản thứ hai
        db.rollback()
        existing = db.scalars(select(Shipment).where(Shipment.order_id == order_id)).first()
        return existing, False
    db.refresh(shipment)
    SHIPMENTS_CREATED.inc()
    SHIPMENT_STATUS_UPDATES.labels(ShipmentStatus.CREATED.value).inc()
    logger.info("Tạo shipment %s cho đơn %s", shipment.id, order_id)
    return shipment, True


def get_by_order(db: Session, order_id: int) -> Shipment:
    shipment = db.scalars(select(Shipment).where(Shipment.order_id == order_id)).first()
    if shipment is None:
        raise NotFoundError(f"Đơn {order_id} chưa có shipment", code="SHIPMENT_NOT_FOUND")
    return shipment


def list_shipments(db: Session, params: PageParams, status: ShipmentStatus | None):
    query = select(Shipment)
    if status is not None:
        query = query.where(Shipment.status == status.value)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(query.order_by(Shipment.id.desc()).offset(params.offset).limit(params.page_size)).all()
    return rows, total


def update_status(
    db: Session, shipment_id: int, new: ShipmentStatus, note: str | None, order: OrderClient
) -> tuple[Shipment, str]:
    """Admin đẩy shipment sang bước kế tiếp. Trả (shipment, order_sync).

    Gửi lại đúng trạng thái hiện tại (DELIVERING/DELIVERED) chỉ báo lại cho Order, dùng khi lần báo trước lỗi.
    Lệch thứ tự (nhảy bước, đi lùi) trả 409.
    """
    shipment = db.execute(
        select(Shipment).where(Shipment.id == shipment_id).with_for_update()
    ).scalar_one_or_none()
    if shipment is None:
        raise NotFoundError(f"Không tìm thấy shipment {shipment_id}", code="SHIPMENT_NOT_FOUND")

    current = ShipmentStatus(shipment.status)
    if new == current and new in NOTIFY_ORDER:
        db.rollback()
        return shipment, "OK" if order.report_delivery(shipment.order_id, new.value) else "FAILED"
    if not can_advance(current, new):
        db.rollback()
        raise ConflictError(
            f"Không thể chuyển shipment từ {current.value} sang {new.value}",
            code="INVALID_STATUS_TRANSITION",
            details={"current": current.value, "requested": new.value},
        )

    shipment.status = new.value
    shipment.events.append(ShipmentEvent(status=new.value, note=note))
    db.commit()
    db.refresh(shipment)
    SHIPMENT_STATUS_UPDATES.labels(new.value).inc()
    logger.info("Shipment %s -> %s", shipment.id, new.value)

    if new not in NOTIFY_ORDER:
        return shipment, "NOT_REQUIRED"
    return shipment, "OK" if order.report_delivery(shipment.order_id, new.value) else "FAILED"
