from datetime import datetime, timezone

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

# BIGINT trên PostgreSQL, INTEGER trên SQLite (SQLite chỉ tự tăng với INTEGER).
ID_TYPE = BigInteger().with_variant(Integer(), "sqlite")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True, autoincrement=True)
    # user_id, restaurant_id là ID tham chiếu sang service khác, không có khóa ngoại.
    user_id: Mapped[int] = mapped_column(ID_TYPE, nullable=False, index=True)
    restaurant_id: Mapped[int] = mapped_column(ID_TYPE, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    # Reference to Payment (no cross-database foreign key).
    current_payment_id: Mapped[int | None] = mapped_column(ID_TYPE, nullable=True)
    subtotal: Mapped[int] = mapped_column(Integer, nullable=False)
    shipping_fee: Mapped[int] = mapped_column(Integer, nullable=False)
    total_amount: Mapped[int] = mapped_column(Integer, nullable=False)
    delivery_address: Mapped[str] = mapped_column(String(255), nullable=False)
    note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    items: Mapped[list["OrderItem"]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
        order_by="OrderItem.id",
        lazy="selectin",
    )


class OrderItem(Base):
    __tablename__ = "order_items"
    __table_args__ = (CheckConstraint("quantity BETWEEN 1 AND 20", name="ck_order_items_quantity"),)

    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(
        ID_TYPE, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    menu_item_id: Mapped[int] = mapped_column(ID_TYPE, nullable=False)  # ref sang Restaurant
    # Snapshot tại thời điểm đặt: đổi giá ở Restaurant không làm sai đơn cũ.
    item_name: Mapped[str] = mapped_column(String(150), nullable=False)
    unit_price: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)

    order: Mapped[Order] = relationship(back_populates="items")
