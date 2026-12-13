"""Schema dùng chung: phân trang."""
from datetime import datetime
from typing import Generic, Literal, TypeVar

from fastapi import Query
from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")

ShipmentStatusLiteral = Literal["CREATED", "PICKING_UP", "DELIVERING", "DELIVERED"]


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


# ---------------- Delivery ----------------
class ShippingFeeRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    address: str = Field(min_length=5, max_length=255)


class ShippingFeeResponse(BaseModel):
    distance_km: int
    shipping_fee: int


class CreateShipmentRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    order_id: int = Field(gt=0)
    address: str = Field(min_length=5, max_length=255)


class ShipmentEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    status: str
    note: str | None
    created_at: datetime


class ShipmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: int
    address: str
    status: str
    distance_km: int
    shipping_fee: int
    created_at: datetime
    updated_at: datetime
    events: list[ShipmentEventOut]


class UpdateStatusRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    status: ShipmentStatusLiteral
    note: str | None = Field(default=None, max_length=255)


class UpdateStatusResponse(BaseModel):
    id: int
    status: str
    order_sync: str  # OK | FAILED | NOT_REQUIRED
