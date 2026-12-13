"""Trạng thái shipment: chỉ đi tiến đúng từng bước."""
from enum import Enum


class ShipmentStatus(str, Enum):
    CREATED = "CREATED"
    PICKING_UP = "PICKING_UP"
    DELIVERING = "DELIVERING"
    DELIVERED = "DELIVERED"


ORDER = [ShipmentStatus.CREATED, ShipmentStatus.PICKING_UP, ShipmentStatus.DELIVERING, ShipmentStatus.DELIVERED]
NEXT: dict[ShipmentStatus, ShipmentStatus | None] = {
    a: b for a, b in zip(ORDER, ORDER[1:] + [None])
}

# Hai trạng thái này cần báo cho Order (PICKING_UP thì đơn vẫn PAID).
NOTIFY_ORDER = {ShipmentStatus.DELIVERING, ShipmentStatus.DELIVERED}


def can_advance(current: ShipmentStatus, new: ShipmentStatus) -> bool:
    return NEXT[current] == new
