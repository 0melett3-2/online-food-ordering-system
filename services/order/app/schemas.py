"""Schema dùng chung: phân trang."""
from typing import Generic, Literal, TypeVar

from datetime import datetime

from fastapi import Query
from pydantic import BaseModel, ConfigDict, Field, field_validator

T = TypeVar("T")


class PageParams:
    def __init__(
        self,
        page: int = Query(default=1, ge=1),
        page_size: int = Query(default=20, ge=1, le=100),
    ) -> None:
        self.page = page
        self.page_size = page_size

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int


# ---------------- Order ----------------
class OrderItemIn(BaseModel):
    menu_item_id: int = Field(gt=0)
    quantity: int = Field(ge=1, le=20)


class CreateOrderRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    items: list[OrderItemIn] = Field(min_length=1, max_length=20)
    delivery_address: str = Field(min_length=5, max_length=255)
    note: str | None = Field(default=None, max_length=255)

    @field_validator("items")
    @classmethod
    def _no_duplicate_items(cls, items: list[OrderItemIn]) -> list[OrderItemIn]:
        ids = [i.menu_item_id for i in items]
        if len(ids) != len(set(ids)):
            raise ValueError("Mỗi món chỉ xuất hiện một dòng; hãy gộp số lượng")
        return items


class OrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    menu_item_id: int
    item_name: str
    unit_price: int
    quantity: int


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    restaurant_id: int
    status: str
    items: list[OrderItemOut]
    subtotal: int
    shipping_fee: int
    total_amount: int
    delivery_address: str
    note: str | None
    # Có giá trị khi Payment đã tạo phiên thanh toán (từ giai đoạn 5).
    checkout_url: str | None = None
    created_at: datetime
    updated_at: datetime


# ---------------- Callback nội bộ và theo dõi ----------------
class PaymentStatusIn(BaseModel):
    status: Literal["SUCCEEDED", "FAILED"]
    payment_id: int = Field(gt=0)


class DeliveryStatusIn(BaseModel):
    status: Literal["DELIVERING", "DELIVERED"]


class StatusChangeOut(BaseModel):
    order_status: str
    result: str  # updated | ignored


class ShipmentEventOut(BaseModel):
    status: str
    note: str | None = None
    created_at: datetime


class ShipmentOut(BaseModel):
    id: int
    status: str
    distance_km: int
    shipping_fee: int
    events: list[ShipmentEventOut]


class TrackingOut(BaseModel):
    order_id: int
    order_status: str
    shipment: ShipmentOut | None = None
