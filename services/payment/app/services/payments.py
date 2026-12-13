"""Logic thanh toán, không phụ thuộc FastAPI."""
import json
import logging
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.clients.order import OrderClient
from app.clients.stripe_gateway import SessionNotOpen, SignatureError, StripeGateway
from app.config import Settings
from app.deps import CurrentUser
from app.domain import HANDLED_EVENTS, PaymentStatus
from app.errors import AppError, ConflictError, NotFoundError, ServiceUnavailableError
from app.metrics import PAYMENTS_TOTAL, WEBHOOK_EVENTS
from app.models import Payment, PaymentCancellation, PaymentEvent

logger = logging.getLogger(__name__)

MIN_USD_CENTS = 50  # mức tối thiểu của Stripe


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(dt: datetime | None) -> datetime | None:
    """SQLite trả datetime không có múi giờ; coi là UTC để so sánh được."""
    if dt is not None and dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _set_status(payment: Payment, status: PaymentStatus) -> None:
    payment.status = status.value
    PAYMENTS_TOTAL.labels(status.value).inc()


def stripe_amount(amount_vnd: int, settings: Settings) -> tuple[int, str]:
    """Trả (unit_amount, currency) gửi cho Stripe.

    vnd: Stripe coi VND là tiền không có phần thập phân nên truyền thẳng.
    usd: quy đổi cố định VND_PER_USD, đơn vị cent, tối thiểu 50 cent (chỉ cho môi trường test).
    """
    currency = settings.payment_currency.lower()
    if currency == "usd":
        return max(MIN_USD_CENTS, round(amount_vnd / settings.vnd_per_usd * 100)), "usd"
    return amount_vnd, "vnd"


def _lock_order(db: Session, order_id: int) -> None:
    """Serialize all mutations per order, including its first payment (PostgreSQL).

    SQLite is only for sequential unit tests. Never claim it verifies this lock.
    Locks are transaction-scoped; no callback to Order while holding one.
    """
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text("SET LOCAL lock_timeout = '4s'"))
        try:
            db.execute(text("SELECT pg_advisory_xact_lock(CAST(:oid AS BIGINT))"), {"oid": order_id})
        except OperationalError as exc:
            if getattr(exc.orig, "pgcode", None) == "55P03":
                db.rollback()
                raise ServiceUnavailableError("Thanh toán đang được xử lý, hãy thử lại", code="PAYMENT_BUSY") from None
            raise


def latest_payment(db: Session, order_id: int) -> Payment | None:
    return db.scalars(
        select(Payment).where(Payment.order_id == order_id).order_by(Payment.id.desc()).limit(1)
        .execution_options(populate_existing=True)
    ).first()


def _successful_payment(db: Session, order_id: int) -> Payment | None:
    return db.scalars(select(Payment).where(
        Payment.order_id == order_id, Payment.status == PaymentStatus.SUCCEEDED.value
    ).order_by(Payment.id.desc()).limit(1).execution_options(populate_existing=True)).first()


def _pending_payment(db: Session, order_id: int) -> Payment | None:
    return db.scalars(select(Payment).where(
        Payment.order_id == order_id, Payment.status == PaymentStatus.PENDING.value
    ).execution_options(populate_existing=True)).one_or_none()


def _already_paid(order_id: int) -> ConflictError:
    return ConflictError("Đơn này đã được thanh toán", code="PAYMENT_ALREADY_COMPLETED",
                         details={"order_id": order_id})


def _unresolved(payment: Payment) -> ServiceUnavailableError:
    return ServiceUnavailableError(
        "Chưa xác minh được phiên Stripe cũ; cần đối soát trước khi tiếp tục",
        code="PAYMENT_RECONCILIATION_REQUIRED", details={"payment_id": payment.id, "order_id": payment.order_id},
    )


def _reserve(db: Session, order_id: int, user_id: int, amount: int, settings: Settings) -> Payment:
    """Persist the exact Stripe parameters and a unique key BEFORE any remote side effect."""
    unit_amount, currency = stripe_amount(amount, settings)
    payment = Payment(order_id=order_id, user_id=user_id, amount=amount, currency=currency,
                      status=PaymentStatus.PENDING.value)
    db.add(payment)
    db.flush()
    base = settings.public_base_url.rstrip("/")
    expires_at = _now() + timedelta(minutes=settings.checkout_ttl_minutes)
    payment.stripe_create_params = json.dumps({
        "order_id": order_id, "payment_id": payment.id, "unit_amount": unit_amount, "currency": currency,
        "success_url": f"{base}/payments/return?order_id={order_id}&session_id={{CHECKOUT_SESSION_ID}}",
        "cancel_url": f"{base}/payments/return?order_id={order_id}&cancelled=1",
        "expires_at": int(expires_at.timestamp()), "idempotency_key": f"food-payment-{uuid4()}",
    })
    payment.expires_at = expires_at
    PAYMENTS_TOTAL.labels(PaymentStatus.PENDING.value).inc()
    db.commit()
    return payment


def _materialize(db: Session, payment: Payment, stripe: StripeGateway):
    """Recover a possibly successful remote create using exactly the same key and parameters.

    Stripe may evict keys after 24h. Fail closed rather than create a second chargeable session.
    A stale attempt with unknown outcome requires manual reconciliation, not a new key.
    """
    if payment.stripe_session_id:
        return stripe.retrieve_session(payment.stripe_session_id)
    created = _aware(payment.created_at)
    if not payment.stripe_create_params or not created or _now() - created >= timedelta(hours=23):
        raise _unresolved(payment)
    params = json.loads(payment.stripe_create_params)
    session = stripe.create_session(**params)
    payment.stripe_session_id = session.id
    payment.checkout_url = session.url
    payment.expires_at = session.expires_at or payment.expires_at
    db.flush()
    return session


def _check_identity(payment: Payment, user_id: int, amount: int) -> None:
    if payment.user_id != user_id or payment.amount != amount:
        raise ConflictError("Thông tin đơn không khớp lần thanh toán trước", code="PAYMENT_ORDER_MISMATCH")


def _check_legacy_history(db: Session, order_id: int, stripe: StripeGateway) -> None:
    """The old implementation could label a still-open/paid session CANCELLED locally.

    Never trust that historical flag before a new payment or a cancellation. For the old
    data only, verify the actual remote state; an ambiguous session blocks the operation.
    """
    rows = db.scalars(select(Payment).where(
        Payment.order_id == order_id,
        Payment.stripe_create_params.is_(None),
        Payment.status.in_([PaymentStatus.CANCELLED.value, PaymentStatus.FAILED.value]),
    )).all()
    for old in rows:
        if not old.stripe_session_id:
            raise _unresolved(old)
        session = stripe.retrieve_session(old.stripe_session_id)
        if session.payment_status == "paid":
            raise _already_paid(order_id)
        if session.status == "open" and session.payment_status == "unpaid":
            try:
                stripe.expire_session(session.id)
                continue
            except SessionNotOpen:
                session = stripe.retrieve_session(session.id)
                if session.payment_status == "paid":
                    raise _already_paid(order_id) from None
        if session.status != "expired" or session.payment_status != "unpaid":
            raise _unresolved(old)


# ---------------------------------------------------------------- tạo phiên
def create_payment(
    db: Session, *, order_id: int, user_id: int, amount: int, stripe: StripeGateway, settings: Settings
) -> tuple[Payment, bool]:
    """Never replace a session unless Stripe confirms it expired and did not collect funds."""
    reserved_id = None
    while True:
        _lock_order(db, order_id)
        if _successful_payment(db, order_id):
            raise _already_paid(order_id)
        if db.get(PaymentCancellation, order_id) is not None:
            raise ConflictError("Đơn đã yêu cầu hủy thanh toán", code="PAYMENT_ORDER_CANCELLED")
        _check_legacy_history(db, order_id, stripe)
        latest = latest_payment(db, order_id)
        if latest:
            _check_identity(latest, user_id, amount)
        current = _pending_payment(db, order_id)
        if current is None:
            reserved_id = _reserve(db, order_id, user_id, amount, settings).id
            # Reservation commits and releases lock. Reacquire and re-check cancellation/status.
            continue
        _check_identity(current, user_id, amount)
        try:
            session = _materialize(db, current, stripe)
            if session.payment_status == "paid" or session.status == "complete":
                # Preserve any recovered session ID, but let the signed webhook settle payment.
                db.commit()
                if session.payment_status == "paid":
                    raise _already_paid(order_id)
                raise _unresolved(current)
            if session.status == "open" and session.payment_status == "unpaid" and session.url:
                current.checkout_url = session.url
                current.expires_at = session.expires_at or current.expires_at
                db.commit()
                return current, current.id == reserved_id
            if session.status != "expired" or session.payment_status != "unpaid":
                raise _unresolved(current)
            _set_status(current, PaymentStatus.FAILED)
            # Commit only after confirming that the old session cannot accept payment.
            db.commit()
            # Never loop creating fresh expired sessions on a broken upstream.
            if current.id == reserved_id:
                raise _unresolved(current)
        except Exception:
            db.rollback()
            raise


# --------------------------------------------------------------- hết hạn
def expire_for_order(db: Session, order_id: int, stripe: StripeGateway) -> str:
    """Close the remote session, then persist a fence even if no payment existed yet."""
    _lock_order(db, order_id)
    if _successful_payment(db, order_id):
        raise _already_paid(order_id)
    if db.get(PaymentCancellation, order_id) is not None:
        db.commit()
        return "nothing_to_expire"
    _check_legacy_history(db, order_id, stripe)
    payment = _pending_payment(db, order_id)
    if payment is not None:
        session = _materialize(db, payment, stripe)
        if session.payment_status == "paid":
            db.commit()
            raise _already_paid(order_id)
        if session.status == "open" and session.payment_status == "unpaid":
            try:
                stripe.expire_session(session.id)
            except SessionNotOpen:
                session = stripe.retrieve_session(session.id)
                if session.payment_status == "paid":
                    db.commit()
                    raise _already_paid(order_id) from None
                if session.status != "expired" or session.payment_status != "unpaid":
                    raise _unresolved(payment) from None
        elif session.status != "expired" or session.payment_status != "unpaid":
            raise _unresolved(payment)
        _set_status(payment, PaymentStatus.CANCELLED)
    db.add(PaymentCancellation(order_id=order_id))
    db.commit()
    return "cancelled" if payment is not None else "nothing_to_expire"


def current_payment_status(db: Session, order_id: int) -> tuple[int | None, str | None]:
    _lock_order(db, order_id)
    payment = latest_payment(db, order_id)
    paid = _successful_payment(db, order_id)
    if paid:
        return paid.id, paid.status
    if db.get(PaymentCancellation, order_id) is not None:
        return (payment.id if payment else None), PaymentStatus.CANCELLED.value
    return (payment.id, payment.status) if payment else (None, None)


# ---------------------------------------------------------------- xem
def get_for_order(db: Session, user: CurrentUser, order_id: int) -> Payment:
    payment = _successful_payment(db, order_id) or latest_payment(db, order_id)
    # Của người khác trả 404 để không lộ việc tồn tại.
    if payment is None or (not user.is_admin and payment.user_id != user.id):
        raise NotFoundError(f"Không tìm thấy thanh toán của đơn {order_id}", code="PAYMENT_NOT_FOUND")
    return payment


# ---------------------------------------------------------------- webhook
def handle_webhook(
    db: Session, payload: bytes, signature: str | None, *, stripe: StripeGateway, order: OrderClient
) -> tuple[int, dict]:
    """Xử lý webhook Stripe. Trả (mã HTTP, body)."""
    try:
        stripe.verify_webhook(payload, signature)
    except SignatureError:
        WEBHOOK_EVENTS.labels("unknown", "bad_signature").inc()
        raise AppError("Chữ ký webhook không hợp lệ", code="INVALID_SIGNATURE") from None

    try:
        event = json.loads(payload)
        event_id, event_type = event["id"], event["type"]
        obj = event["data"]["object"]
        if not isinstance(event_id, str) or not isinstance(event_type, str) or not isinstance(obj, dict):
            raise ValueError("Invalid Stripe event")
    except (ValueError, KeyError, TypeError):
        WEBHOOK_EVENTS.labels("unknown", "malformed").inc()
        raise AppError("Nội dung webhook không hợp lệ", code="INVALID_PAYLOAD") from None

    if event_type not in HANDLED_EVENTS:
        WEBHOOK_EVENTS.labels(event_type, "ignored").inc()
        return 200, {"result": "ignored"}
    if event_type == "checkout.session.completed" and obj.get("payment_status") != "paid":
        WEBHOOK_EVENTS.labels(event_type, "ignored").inc()
        return 200, {"result": "ignored"}

    session_id = obj.get("id")
    if not isinstance(session_id, str) or not session_id:
        raise AppError("Thiếu session id", code="INVALID_PAYLOAD")
    payment = db.scalars(select(Payment).where(Payment.stripe_session_id == session_id)).first()
    metadata = obj.get("metadata") or {}
    if payment is None and isinstance(metadata, dict):
        # A create may have timed out after Stripe accepted it. The committed reservation is still present.
        try:
            candidate = db.get(Payment, int(metadata.get("payment_id", "")))
            if (candidate and candidate.order_id == int(metadata.get("order_id", ""))
                    and candidate.stripe_create_params
                    and metadata.get("attempt_key") == json.loads(candidate.stripe_create_params)["idempotency_key"]):
                payment = candidate
        except (TypeError, ValueError, OverflowError):
            pass
    if payment is None:
        logger.warning("Webhook %s cho phiên không biết: %s", event_id, session_id)
        WEBHOOK_EVENTS.labels(event_type, "unknown_session").inc()
        return 200, {"result": "unknown_session"}

    order_id, payment_id = payment.order_id, payment.id
    _lock_order(db, order_id)
    payment = db.get(Payment, payment_id, populate_existing=True)
    if payment.stripe_session_id not in (None, session_id):
        logger.error("STRIPE_SESSION_MISMATCH payment_id=%s", payment_id)
        db.rollback()
        return 500, {"result": "session_mismatch"}
    if payment.stripe_create_params:
        params = json.loads(payment.stripe_create_params)
        if ((obj.get("amount_total") is not None and obj["amount_total"] != params["unit_amount"])
                or (obj.get("currency") is not None and obj["currency"].lower() != params["currency"])):
            logger.error("STRIPE_AMOUNT_MISMATCH payment_id=%s", payment_id)
            db.rollback()
            return 500, {"result": "amount_mismatch"}
    payment.stripe_session_id = session_id
    record = db.scalars(select(PaymentEvent).where(PaymentEvent.stripe_event_id == event_id)
                        .execution_options(populate_existing=True)).first()
    if record is not None and record.processed:
        db.rollback()
        WEBHOOK_EVENTS.labels(event_type, "duplicate").inc()
        return 200, {"result": "duplicate"}
    if record is None:
        record = PaymentEvent(payment_id=payment_id, stripe_event_id=event_id, event_type=event_type)
        db.add(record)
    if event_type == "checkout.session.completed":
        # Detect a historical or unexpected second successful attempt; do not silently discard funds.
        prior = _successful_payment(db, order_id)
        if prior and prior.id != payment_id:
            logger.error("MULTIPLE_PAYMENT_SUCCESS order=%s payment=%s previous=%s", order_id, payment_id, prior.id)
        # A signed paid event is a monetary fact: never discard it, even after local cancellation.
        if payment.status != PaymentStatus.SUCCEEDED.value:
            if payment.status == PaymentStatus.CANCELLED.value:
                logger.warning("THANH TOAN SAU KHI HUY: đơn %s, payment %s", order_id, payment_id)
            _set_status(payment, PaymentStatus.SUCCEEDED)
    elif payment.status == PaymentStatus.PENDING.value:
        _set_status(payment, PaymentStatus.FAILED)
    db.flush()
    status = PaymentStatus(payment.status)
    latest = latest_payment(db, order_id)
    notify = status == PaymentStatus.SUCCEEDED or (status == PaymentStatus.FAILED and latest.id == payment_id)
    record_id = record.id
    db.commit()  # release all Payment locks BEFORE calling Order

    if notify and not order.report_payment(order_id, payment_id, status.value):
        WEBHOOK_EVENTS.labels(event_type, "order_unreachable").inc()
        return 500, {"result": "order_unreachable"}
    # Two concurrent deliveries may notify twice, but Order's row lock makes the effects idempotent.
    _lock_order(db, order_id)
    record = db.get(PaymentEvent, record_id, populate_existing=True)
    if not record.processed:
        record.processed = True
        record.processed_at = _now()
    db.commit()
    WEBHOOK_EVENTS.labels(event_type, "processed").inc()
    return 200, {"result": "processed", "payment_status": status.value}
