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


# ---------------- Payment ----------------
class CreatePaymentRequest(BaseModel):
    order_id: int = Field(gt=0)
    user_id: int = Field(gt=0)
    amount: int = Field(gt=0, le=2_000_000_000)


class PaymentSessionOut(BaseModel):
    payment_id: int
    status: str
    checkout_url: str | None
    expires_at: datetime | None


class ExpireOut(BaseModel):
    result: str  # cancelled | nothing_to_expire


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: int
    user_id: int
    amount: int
    currency: str
    status: str
    checkout_url: str | None
    expires_at: datetime | None
    created_at: datetime
    updated_at: datetime


class CurrentPaymentOut(BaseModel):
    payment_id: int | None
    status: str | None
