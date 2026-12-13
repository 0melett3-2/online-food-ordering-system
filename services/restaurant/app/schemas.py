"""Schema dùng chung: phân trang."""
from typing import Generic, TypeVar

from datetime import datetime

from fastapi import Query
from pydantic import BaseModel, ConfigDict, Field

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


# ---------------- Restaurant ----------------
MAX_PRICE = 100_000_000  # 100 triệu VND, chặn nhập nhầm
PHONE_PATTERN = r"^[0-9+\-\s()]{6,20}$"


class _Input(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)


class RestaurantCreate(_Input):
    name: str = Field(min_length=1, max_length=150)
    address: str = Field(min_length=1, max_length=255)
    phone: str | None = Field(default=None, pattern=PHONE_PATTERN)
    is_active: bool = True


class RestaurantUpdate(_Input):
    """PUT thay toàn bộ: các trường bắt buộc, riêng phone có thể null để xóa."""
    name: str = Field(min_length=1, max_length=150)
    address: str = Field(min_length=1, max_length=255)
    phone: str | None = Field(default=None, pattern=PHONE_PATTERN)
    is_active: bool


class RestaurantOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    address: str
    phone: str | None
    is_active: bool
    created_at: datetime


class MenuItemCreate(_Input):
    name: str = Field(min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=1000)
    price: int = Field(gt=0, le=MAX_PRICE, description="Giá (VND, số nguyên)")
    is_available: bool = True


class MenuItemUpdate(_Input):
    name: str = Field(min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=1000)
    price: int = Field(gt=0, le=MAX_PRICE)
    is_available: bool


class AvailabilityUpdate(BaseModel):
    is_available: bool


class MenuItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    restaurant_id: int
    name: str
    description: str | None
    price: int
    is_available: bool
    created_at: datetime


# ---- Nội bộ: Order tra cứu món ----
class LookupRequest(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=50)


class LookupItem(BaseModel):
    id: int
    restaurant_id: int
    name: str
    price: int
    is_available: bool
    restaurant_is_active: bool


class LookupResponse(BaseModel):
    items: list[LookupItem]
    missing_ids: list[int]
