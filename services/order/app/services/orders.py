"""Logic nghiệp vụ đơn hàng, không phụ thuộc FastAPI."""
import logging
import time

from sqlalchemy import func, select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.clients.delivery import DeliveryClient
from app.clients.payment import PaymentClient
from app.clients.restaurant import RestaurantClient
from app.config import Settings
from app.deps import CurrentUser
from app.domain import OrderStatus, can_transition
from app.errors import AppError, ConflictError, NotFoundError, ServiceUnavailableError, UnprocessableError
from app.metrics import ORDER_TRANSITIONS, ORDERS_CREATED
from app.models import Order, OrderItem
from app.schemas import CreateOrderRequest, OrderOut, PageParams, ShipmentOut, TrackingOut

logger = logging.getLogger(__name__)


def create_order(
    db: Session,
    user: CurrentUser,
    body: CreateOrderRequest,
    restaurants: RestaurantClient,
    delivery: DeliveryClient,
    payment: PaymentClient,
    max_total: int,
) -> OrderOut:
    """Kiểm tra món, báo giá ship, lưu đơn `PENDING` trong một transaction, rồi tạo phiên thanh toán.

    Lỗi ở Restaurant hoặc Delivery (503/502) xảy ra TRƯỚC khi ghi DB nên không để lại đơn dở dang.
    Lỗi ở Payment xảy ra SAU khi ghi: đơn giữ PENDING và khách thanh toán lại bằng POST /orders/{id}/pay.
    """
    found = restaurants.lookup([line.menu_item_id for line in body.items])
    if found.missing_ids:
        raise UnprocessableError(
            "Có món không tồn tại", code="MENU_ITEM_NOT_FOUND", details={"missing_ids": found.missing_ids}
        )

    restaurant_ids = sorted({item.restaurant_id for item in found.items})
    if len(restaurant_ids) != 1:
        raise UnprocessableError(
            "Một đơn chỉ được đặt món của một nhà hàng",
            code="MIXED_RESTAURANTS",
            details={"restaurant_ids": restaurant_ids},
        )

    unavailable = [
        {"menu_item_id": item.id, "name": item.name,
         "reason": "restaurant_inactive" if not item.restaurant_is_active else "out_of_stock"}
        for item in found.items
        if not item.is_available or not item.restaurant_is_active
    ]
    if unavailable:
        raise ConflictError(
            "Có món hiện không thể đặt", code="ITEM_UNAVAILABLE", details={"items": unavailable}
        )

    # Giá luôn lấy từ Restaurant, không bao giờ tin dữ liệu client.
    by_id = {item.id: item for item in found.items}
    subtotal = sum(by_id[line.menu_item_id].price * line.quantity for line in body.items)

    quote = delivery.quote(body.delivery_address)
    total = subtotal + quote.shipping_fee
    if total > max_total:
        raise UnprocessableError(
            "Giá trị đơn vượt mức tối đa", code="ORDER_TOTAL_TOO_LARGE", details={"max_total": max_total}
        )

    order = Order(
        user_id=user.id,
        restaurant_id=restaurant_ids[0],
        status=OrderStatus.PENDING.value,
        subtotal=subtotal,
        shipping_fee=quote.shipping_fee,
        total_amount=total,
        delivery_address=body.delivery_address,
        note=body.note or None,
        items=[
            OrderItem(
                menu_item_id=line.menu_item_id,
                item_name=by_id[line.menu_item_id].name,
                unit_price=by_id[line.menu_item_id].price,
                quantity=line.quantity,
            )
            for line in body.items
        ],
    )
    db.add(order)
    db.commit()
    db.refresh(order)

    ORDERS_CREATED.inc()
    ORDER_TRANSITIONS.labels(OrderStatus.PENDING.value).inc()
    logger.info("Đã tạo đơn %s (user %s, tổng %s)", order.id, user.id, order.total_amount)

    # Serialize the initial create with concurrent /pay, /cancel and webhook callbacks.
    order = _lock_order(db, order.id)
    if order.status not in (OrderStatus.PENDING.value, OrderStatus.PAYMENT_FAILED.value):
        return _with_checkout(order, None)
    try:
        session = payment.create(order.id, user.id, order.total_amount)
    except ConflictError:
        raise  # không xảy ra với đơn mới; giữ nguyên để không che lỗi thật
    except AppError as exc:
        logger.warning("Tạo phiên thanh toán cho đơn %s thất bại: %s", order.id, exc.code)
        raise ServiceUnavailableError(
            "Chưa tạo được phiên thanh toán; đơn đã lưu, hãy thanh toán lại sau",
            code="PAYMENT_UNAVAILABLE",
            details={"order_id": order.id, "retry": f"POST /orders/{order.id}/pay"},
        ) from None
    order.current_payment_id = session.payment_id
    if order.status == OrderStatus.PAYMENT_FAILED.value:
        _move(order, OrderStatus.PENDING)
    db.commit()
    return _with_checkout(order, session.checkout_url)


def _with_checkout(order: Order, checkout_url: str | None) -> OrderOut:
    out = OrderOut.model_validate(order)
    out.checkout_url = checkout_url
    return out


def list_orders(db: Session, user: CurrentUser, params: PageParams, status: OrderStatus | None):
    query = select(Order)
    if not user.is_admin:
        query = query.where(Order.user_id == user.id)
    if status is not None:
        query = query.where(Order.status == status.value)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(
        query.order_by(Order.id.desc()).offset(params.offset).limit(params.page_size)
    ).all()
    return rows, total


def get_order(db: Session, user: CurrentUser, order_id: int) -> Order:
    order = db.get(Order, order_id)
    # Đơn của người khác trả 404 (không phải 403) để không lộ việc đơn có tồn tại.
    if order is None or (not user.is_admin and order.user_id != user.id):
        raise NotFoundError(f"Không tìm thấy đơn hàng {order_id}", code="ORDER_NOT_FOUND")
    return order


# ---------------------------------------------------------------- chuyển trạng thái
def _lock_order(db: Session, order_id: int) -> Order | None:
    """Đọc đơn kèm khóa dòng (PostgreSQL) để callback và hủy đơn không ghi đè nhau."""
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text("SET LOCAL lock_timeout = '4s'"))
    try:
        return db.execute(
            select(Order).where(Order.id == order_id).with_for_update()
            .execution_options(populate_existing=True)
        ).scalar_one_or_none()
    except OperationalError as exc:
        if getattr(exc.orig, "pgcode", None) == "55P03":
            db.rollback()
            raise ServiceUnavailableError("Đơn đang được xử lý, hãy thử lại", code="ORDER_BUSY") from None
        raise


def _move(order: Order, new: OrderStatus) -> bool:
    """Chuyển trạng thái nếu hợp lệ. Trả False (không đổi gì) nếu không hợp lệ."""
    if not can_transition(OrderStatus(order.status), new):
        return False
    order.status = new.value
    ORDER_TRANSITIONS.labels(new.value).inc()
    return True


def _lock_owned_order(db: Session, user: CurrentUser, order_id: int) -> Order:
    order = _lock_order(db, order_id)
    if order is None or (not user.is_admin and order.user_id != user.id):
        raise NotFoundError(f"Không tìm thấy đơn hàng {order_id}", code="ORDER_NOT_FOUND")
    return order


# ---------------------------------------------------------------- hủy và thanh toán lại
def cancel_order(db: Session, user: CurrentUser, order_id: int, payment: PaymentClient) -> Order:
    order = _lock_owned_order(db, user, order_id)
    if order.status != OrderStatus.PENDING.value:
        raise ConflictError(
            f"Chỉ hủy được đơn PENDING (đơn đang {order.status})", code="ORDER_NOT_CANCELLABLE",
            details={"status": order.status},
        )
    # Đóng phiên Stripe TRƯỚC. Payment lỗi/không phản hồi thì lỗi nổi lên và đơn không bị hủy
    # (an toàn hơn là hủy đơn mà phiên thanh toán vẫn còn mở). Khách vừa trả xong: 409.
    payment.expire(order_id)

    if not _move(order, OrderStatus.CANCELLED):
        raise ConflictError(
            "Đơn vừa đổi trạng thái, không thể hủy", code="ORDER_NOT_CANCELLABLE",
            details={"status": order.status},
        )
    db.commit()
    db.refresh(order)
    logger.info("Đã hủy đơn %s", order_id)
    return order


def pay_order(db: Session, user: CurrentUser, order_id: int, payment: PaymentClient) -> OrderOut:
    """Lấy lại hoặc tạo lại phiên thanh toán cho đơn PENDING / PAYMENT_FAILED."""
    order = _lock_owned_order(db, user, order_id)
    if order.status not in (OrderStatus.PENDING.value, OrderStatus.PAYMENT_FAILED.value):
        raise ConflictError(
            f"Đơn đang {order.status} nên không thanh toán được", code="ORDER_NOT_PAYABLE",
            details={"status": order.status},
        )
    try:
        session = payment.create(order.id, order.user_id, order.total_amount)
    except ConflictError:
        raise
    except AppError as exc:
        raise ServiceUnavailableError(
            "Chưa tạo được phiên thanh toán, hãy thử lại sau",
            code="PAYMENT_UNAVAILABLE", details={"order_id": order_id, "reason": exc.code},
        ) from None

    order.current_payment_id = session.payment_id
    if order.status == OrderStatus.PAYMENT_FAILED.value:
        _move(order, OrderStatus.PENDING)
    db.commit()
    return _with_checkout(order, session.checkout_url)


# ---------------------------------------------------------------- callback nội bộ
def apply_payment_status(
    db: Session, order_id: int, status: str, payment_id: int, payment: PaymentClient,
) -> tuple[Order, str]:
    """Reject stale failures, honor verified money received, and serialize with create/pay/cancel."""
    order = _lock_order(db, order_id)
    if order is None:
        raise NotFoundError(f"Không tìm thấy đơn hàng {order_id}", code="ORDER_NOT_FOUND")
    if order.status not in (OrderStatus.PENDING.value, OrderStatus.PAYMENT_FAILED.value):
        if status == "SUCCEEDED" and order.status == OrderStatus.CANCELLED.value:
            logger.warning("THANH TOAN SAU KHI HUY: đơn %s, payment %s", order_id, payment_id)
        elif status == "SUCCEEDED" and order.current_payment_id not in (None, payment_id):
            logger.error("MULTIPLE_PAYMENT_SUCCESS order=%s payment=%s current=%s",
                         order_id, payment_id, order.current_payment_id)
        db.rollback()
        return order, "ignored"

    if status == "FAILED":
        if order.current_payment_id is not None and payment_id < order.current_payment_id:
            db.rollback()
            return order, "ignored"
        # A /pay HTTP response may have been lost: ask Payment's committed state, not just our cached ID.
        # Payment releases its DB lock before invoking this callback, avoiding a circular lock.
        current = payment.current(order_id)
        if current.payment_id != payment_id or current.status != "FAILED":
            logger.info("Bỏ qua lỗi thanh toán cũ: đơn %s, payment %s", order_id, payment_id)
            db.rollback()
            return order, "ignored"
        order.current_payment_id = payment_id
        moved = _move(order, OrderStatus.PAYMENT_FAILED)
        db.commit()
        return order, "updated" if moved else "ignored"

    # SUCCEEDED is a verified monetary fact. If a retry's HTTP response was lost, its callback
    # may arrive before current_payment_id was stored. Recover it, rather than lose paid funds.
    if order.current_payment_id is not None and payment_id < order.current_payment_id:
        logger.warning("STALE_PAYMENT_SUCCEEDED order=%s payment=%s current=%s",
                       order_id, payment_id, order.current_payment_id)
    order.current_payment_id = payment_id
    if order.status == OrderStatus.PAYMENT_FAILED.value:
        _move(order, OrderStatus.PENDING)
    _move(order, OrderStatus.PAID)
    db.commit()
    return order, "updated"


def apply_delivery_status(db: Session, order_id: int, status: str) -> tuple[Order, str]:
    """Delivery báo DELIVERING hoặc DELIVERED. Gọi lặp an toàn.

    Nếu thông báo DELIVERING bị mất, DELIVERED đến khi đơn còn PAID thì đi qua DELIVERING rồi COMPLETED
    (cả hai bước đều là chuyển hợp lệ), để đơn không kẹt vĩnh viễn.
    """
    order = _lock_order(db, order_id)
    if order is None:
        raise NotFoundError(f"Không tìm thấy đơn hàng {order_id}", code="ORDER_NOT_FOUND")
    moved = False
    if status == "DELIVERING":
        moved = _move(order, OrderStatus.DELIVERING)
    else:
        if order.status == OrderStatus.PAID.value:
            _move(order, OrderStatus.DELIVERING)
            moved = True
        moved = _move(order, OrderStatus.COMPLETED) or moved
    if moved:
        db.commit()
        db.refresh(order)
        return order, "updated"
    logger.info("Bỏ qua delivery-status %s: đơn %s đang %s", status, order_id, order.status)
    db.rollback()
    return order, "ignored"


# ---------------------------------------------------------------- shipment
def create_shipment_with_retry(
    delivery: DeliveryClient, order_id: int, address: str, settings: Settings
) -> bool:
    """Tạo shipment sau khi đơn PAID, thử nhiều lần. Delivery idempotent theo order_id nên lặp an toàn.

    Thất bại hết: đơn vẫn PAID, ghi log ERROR để xử lý; xem tracking sẽ tự thử lại.
    """
    delay = settings.shipment_retry_delay
    for attempt in range(1, settings.shipment_create_attempts + 1):
        try:
            delivery.create_shipment(order_id, address)
            return True
        except AppError as exc:
            logger.warning("Tạo shipment cho đơn %s thất bại (lần %s): %s", order_id, attempt, exc.code)
            if attempt < settings.shipment_create_attempts:
                time.sleep(delay)
                delay *= 2
    logger.error("SHIPMENT_CREATE_FAILED order_id=%s", order_id)
    return False


def tracking(db: Session, user: CurrentUser, order_id: int, delivery: DeliveryClient) -> TrackingOut:
    order = get_order(db, user, order_id)
    out = TrackingOut(order_id=order.id, order_status=order.status)
    if order.status not in (
        OrderStatus.PAID.value, OrderStatus.DELIVERING.value, OrderStatus.COMPLETED.value
    ):
        return out  # chưa thanh toán thì không có shipment

    shipment = delivery.get_shipment(order.id)
    if shipment is None and order.status == OrderStatus.PAID.value:
        # Tự chữa: đơn đã PAID nhưng lần tạo shipment trước đó thất bại.
        try:
            shipment = delivery.create_shipment(order.id, order.delivery_address)
        except AppError:
            logger.error("SHIPMENT_CREATE_FAILED order_id=%s (tự chữa khi xem tracking)", order.id)
    if shipment is not None:
        out.shipment = ShipmentOut.model_validate(shipment.model_dump())
    return out
