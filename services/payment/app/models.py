from datetime import datetime, timezone

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

# BIGINT trên PostgreSQL, INTEGER trên SQLite (SQLite chỉ tự tăng với INTEGER).
ID_TYPE = BigInteger().with_variant(Integer(), "sqlite")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Payment(Base):
    """Một đơn có thể có nhiều lần thanh toán (thử lại); bản ghi mới nhất là hiện hành."""

    __tablename__ = "payments"
    __table_args__ = (Index(
        "uq_payment_pending_order", "order_id", unique=True,
        postgresql_where=text("status = 'PENDING'"),
        sqlite_where=text("status = 'PENDING'"),
    ),)

    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True, autoincrement=True)
    # order_id, user_id là ID tham chiếu sang service khác, không có khóa ngoại.
    order_id: Mapped[int] = mapped_column(ID_TYPE, nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ID_TYPE, nullable=False)
    amount: Mapped[int] = mapped_column(Integer, nullable=False)  # VND
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    # PENDING, SUCCEEDED, FAILED, CANCELLED
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    stripe_session_id: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    # Stripe create arguments + idempotency key, committed before the external call.
    stripe_create_params: Mapped[str | None] = mapped_column(Text, nullable=True)
    checkout_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    events: Mapped[list["PaymentEvent"]] = relationship(back_populates="payment")


class PaymentEvent(Base):
    """Sự kiện webhook Stripe đã nhận. stripe_event_id UNIQUE để chống xử lý lặp."""

    __tablename__ = "payment_events"

    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True, autoincrement=True)
    payment_id: Mapped[int] = mapped_column(ID_TYPE, ForeignKey("payments.id"), nullable=False, index=True)
    stripe_event_id: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    event_type: Mapped[str] = mapped_column(String(100), nullable=False)
    # false: đã ghi nhận nhưng chưa báo xong cho Order, Stripe gửi lại thì xử lý tiếp.
    processed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    payment: Mapped[Payment] = relationship(back_populates="events")


class PaymentCancellation(Base):
    """Durable cancellation fence: even a delayed create cannot reopen a cancelled order."""

    __tablename__ = "payment_cancellations"

    order_id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True, autoincrement=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
