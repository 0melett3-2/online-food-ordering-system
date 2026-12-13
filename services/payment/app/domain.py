"""Trạng thái thanh toán."""
from enum import Enum


class PaymentStatus(str, Enum):
    PENDING = "PENDING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


# Chỉ hai trạng thái này cần báo cho Order (CANCELLED xuất phát từ chính Order).
NOTIFY_ORDER = {PaymentStatus.SUCCEEDED, PaymentStatus.FAILED}

HANDLED_EVENTS = {"checkout.session.completed", "checkout.session.expired"}
