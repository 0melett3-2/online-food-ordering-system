"""Trạng thái đơn hàng và các chuyển trạng thái hợp lệ (nguồn sự thật duy nhất)."""
from enum import Enum


class OrderStatus(str, Enum):
    PENDING = "PENDING"
    PAID = "PAID"
    PAYMENT_FAILED = "PAYMENT_FAILED"
    CANCELLED = "CANCELLED"
    DELIVERING = "DELIVERING"
    COMPLETED = "COMPLETED"


S = OrderStatus
ALLOWED_TRANSITIONS: dict[OrderStatus, set[OrderStatus]] = {
    S.PENDING: {S.PAID, S.PAYMENT_FAILED, S.CANCELLED},
    S.PAYMENT_FAILED: {S.PENDING},   # khách thanh toán lại
    S.PAID: {S.DELIVERING},
    S.DELIVERING: {S.COMPLETED},
    S.COMPLETED: set(),
    S.CANCELLED: set(),
}


def can_transition(current: OrderStatus, new: OrderStatus) -> bool:
    return new in ALLOWED_TRANSITIONS[current]
