"""Endpoint công khai của Order (đi qua Gateway)."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.clients.delivery import DeliveryClient, get_delivery_client
from app.clients.payment import PaymentClient, get_payment_client
from app.clients.restaurant import RestaurantClient, get_restaurant_client
from app.config import Settings, get_settings
from app.database import get_db
from app.deps import CurrentUser, get_current_user, require_role
from app.domain import OrderStatus
from app.models import Order
from app.schemas import CreateOrderRequest, OrderOut, Page, PageParams, TrackingOut
from app.services import orders

router = APIRouter(tags=["orders"])


@router.post("/orders", response_model=OrderOut, status_code=201)
def create_order(
    body: CreateOrderRequest,
    user: CurrentUser = Depends(require_role("customer")),
    db: Session = Depends(get_db),
    restaurants: RestaurantClient = Depends(get_restaurant_client),
    delivery: DeliveryClient = Depends(get_delivery_client),
    payment: PaymentClient = Depends(get_payment_client),
    settings: Settings = Depends(get_settings),
) -> OrderOut:
    """Tạo đơn `PENDING` kèm `checkout_url` của Stripe. Chỉ customer được đặt đơn.

    Restaurant hoặc Delivery lỗi: 503, không tạo đơn. Payment lỗi: 503 `PAYMENT_UNAVAILABLE`,
    đơn đã lưu (PENDING) và khách gọi `POST /orders/{id}/pay` để thử lại.
    """
    return orders.create_order(db, user, body, restaurants, delivery, payment, settings.max_order_total)


@router.get("/orders", response_model=Page[OrderOut])
def list_orders(
    status: OrderStatus | None = Query(default=None),
    params: PageParams = Depends(),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Customer xem đơn của mình; admin xem tất cả. Mới nhất trước."""
    rows, total = orders.list_orders(db, user, params, status)
    return Page(items=rows, total=total, page=params.page, page_size=params.page_size)


@router.get("/orders/{order_id}", response_model=OrderOut)
def get_order(
    order_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Order:
    return orders.get_order(db, user, order_id)


@router.post("/orders/{order_id}/cancel", response_model=OrderOut)
def cancel_order(
    order_id: int,
    user: CurrentUser = Depends(require_role("customer")),
    db: Session = Depends(get_db),
    payment: PaymentClient = Depends(get_payment_client),
) -> Order:
    """Chủ đơn hủy đơn PENDING (đóng phiên Stripe trước). 409 nếu đã thanh toán hoặc không còn PENDING."""
    return orders.cancel_order(db, user, order_id, payment)


@router.post("/orders/{order_id}/pay", response_model=OrderOut)
def pay_order(
    order_id: int,
    user: CurrentUser = Depends(require_role("customer")),
    db: Session = Depends(get_db),
    payment: PaymentClient = Depends(get_payment_client),
) -> OrderOut:
    """Lấy lại hoặc tạo lại phiên thanh toán (đơn PENDING hoặc PAYMENT_FAILED)."""
    return orders.pay_order(db, user, order_id, payment)


@router.get("/orders/{order_id}/tracking", response_model=TrackingOut)
def order_tracking(
    order_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
    delivery: DeliveryClient = Depends(get_delivery_client),
) -> TrackingOut:
    """Trạng thái đơn kèm shipment và lịch sử giao hàng (`shipment` là null nếu chưa có)."""
    return orders.tracking(db, user, order_id, delivery)
