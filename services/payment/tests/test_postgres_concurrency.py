"""Real PostgreSQL locks/indexes. Stripe and the remote Order callback are mocked."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.config import get_settings
from app.errors import ConflictError
from app.models import Payment, PaymentCancellation, PaymentEvent
from app.services.payments import create_payment, expire_for_order, handle_webhook
from tests.postgres_fixture import pg_sessions  # noqa: F401
from tests.test_payments import event


def _create(sessions, stripe):
    with sessions() as db:
        return create_payment(db, order_id=12, user_id=2, amount=135000,
                              stripe=stripe, settings=get_settings())[0].id


def test_two_creates_share_one_payment(pg_sessions, stripe):
    start = Barrier(2)
    def work():
        start.wait(timeout=5)
        return _create(pg_sessions, stripe)
    with ThreadPoolExecutor(max_workers=2) as pool:
        a, b = pool.submit(work), pool.submit(work)
        assert a.result(timeout=20) == b.result(timeout=20)
    assert len(stripe.created) == 1
    with pg_sessions() as db:
        assert len(db.scalars(select(Payment)).all()) == 1


def test_create_and_cancel_serialize_and_fence(pg_sessions, stripe):
    start = Barrier(2)
    def create():
        start.wait(timeout=5)
        try:
            _create(pg_sessions, stripe)
        except ConflictError as exc:
            assert exc.code == "PAYMENT_ORDER_CANCELLED"
    def cancel():
        start.wait(timeout=5)
        with pg_sessions() as db:
            expire_for_order(db, 12, stripe)
    with ThreadPoolExecutor(max_workers=2) as pool:
        a, b = pool.submit(create), pool.submit(cancel)
        a.result(timeout=20)
        b.result(timeout=20)
    with pg_sessions() as db:
        assert db.get(PaymentCancellation, 12)
        assert not db.scalars(select(Payment).where(Payment.status == "PENDING")).all()
    assert all(s.status != "open" for s in stripe.sessions.values())
    with pytest.raises(ConflictError):
        _create(pg_sessions, stripe)


def test_duplicate_webhooks_have_one_event_and_one_final_payment(pg_sessions, stripe, order):
    _create(pg_sessions, stripe)
    payload = event("concurrent-event", "checkout.session.completed", "cs_test_1")
    start = Barrier(2)
    def work():
        start.wait(timeout=5)
        with pg_sessions() as db:
            return handle_webhook(db, payload, "valid", stripe=stripe, order=order)[0]
    with ThreadPoolExecutor(max_workers=2) as pool:
        a, b = pool.submit(work), pool.submit(work)
        assert a.result(timeout=20) == b.result(timeout=20) == 200
    with pg_sessions() as db:
        assert db.scalars(select(Payment)).one().status == "SUCCEEDED"
        assert db.scalars(select(PaymentEvent)).one().processed
    # HTTP notification may be repeated; Order's separate concurrent callback test proves its effect is idempotent.
    assert order.calls and all(call == (12, 1, "SUCCEEDED") for call in order.calls)


def test_partial_unique_index_enforced_by_postgres(pg_sessions):
    with pg_sessions() as db:
        for _ in range(2):
            db.add(Payment(order_id=12, user_id=2, amount=135000, currency="vnd", status="PENDING"))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
