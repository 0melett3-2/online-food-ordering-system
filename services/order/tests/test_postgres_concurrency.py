"""Real row-lock tests for Order; remote Payment is mocked."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event

import pytest

from app.clients.payment import ExpireResult
from app.deps import CurrentUser
from app.errors import ConflictError
from app.models import Order
from app.services.orders import apply_payment_status, cancel_order, pay_order
from tests.postgres_fixture import pg_sessions  # noqa: F401


def _seed(sessions):
    with sessions() as db:
        order = Order(user_id=2, restaurant_id=1, status="PENDING", subtotal=55000,
                      shipping_fee=12000, total_amount=67000, delivery_address="Test address",
                      current_payment_id=1)
        db.add(order)
        db.commit()
        return order.id


def test_cancel_prevents_concurrent_pay(pg_sessions):
    oid = _seed(pg_sessions)
    entered = Event()
    release = Event()
    attempted = Event()
    user = CurrentUser(id=2, role="customer")
    class Payment:
        def expire(self, order_id):
            entered.set()
            assert release.wait(3)
            return ExpireResult(result="cancelled")
        def create(self, *args):
            pytest.fail("A CANCELLED order must not call Payment.create")
    p = Payment()
    def cancel():
        with pg_sessions() as db:
            return cancel_order(db, user, oid, p).status
    def pay():
        attempted.set()
        with pg_sessions() as db, pytest.raises(ConflictError) as error:
            pay_order(db, user, oid, p)
        return error.value.code
    with ThreadPoolExecutor(max_workers=2) as pool:
        a = pool.submit(cancel)
        assert entered.wait(5)
        b = pool.submit(pay)
        assert attempted.wait(5)
        release.set()
        assert a.result(timeout=10) == "CANCELLED"
        assert b.result(timeout=10) == "ORDER_NOT_PAYABLE"


def test_concurrent_success_callbacks_apply_once(pg_sessions):
    oid = _seed(pg_sessions)
    start = Barrier(2)
    def work():
        start.wait(timeout=5)
        with pg_sessions() as db:
            return apply_payment_status(db, oid, "SUCCEEDED", 1, None)[1]
    with ThreadPoolExecutor(max_workers=2) as pool:
        a, b = pool.submit(work), pool.submit(work)
        assert sorted([a.result(timeout=10), b.result(timeout=10)]) == ["ignored", "updated"]
    with pg_sessions() as db:
        assert db.get(Order, oid).status == "PAID"
