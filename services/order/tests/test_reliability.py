"""Regression tests for callback correlation and fresh ORM reads."""
from app.clients.payment import PaymentSession
from app.database import SessionLocal
from app.models import Order
from app.services.orders import _lock_order
from tests.conftest import CUSTOMER
from tests.test_orders import place
from tests.test_payment_flow import pay_cb, status_of


def test_old_failed_callback_does_not_change_new_pending_order(client, payment):
    oid = place(client).json()["id"]
    payment.sessions[oid].status = "FAILED"
    assert pay_cb(client, oid, "FAILED").json()["order_status"] == "PAYMENT_FAILED"
    assert client.post(f"/orders/{oid}/pay", headers=CUSTOMER).status_code == 200
    r = pay_cb(client, oid, "FAILED", payment_id=1)
    assert r.json() == {"order_status": "PENDING", "result": "ignored"}
    with SessionLocal() as db:
        assert db.get(Order, oid).current_payment_id == 2


def test_old_failure_after_lost_create_response_is_ignored(client, payment):
    oid = place(client).json()["id"]
    # Payment has created attempt 2 but Order did not receive its HTTP response.
    payment.sessions[oid] = PaymentSession(payment_id=2, status="PENDING", checkout_url=None, expires_at=None)
    assert pay_cb(client, oid, "FAILED", payment_id=1).json()["result"] == "ignored"
    assert status_of(oid) == "PENDING"


def test_success_after_lost_pay_response_recovers_from_payment_failed(client, payment, delivery):
    oid = place(client).json()["id"]
    payment.sessions[oid].status = "FAILED"
    pay_cb(client, oid, "FAILED")
    r = pay_cb(client, oid, "SUCCEEDED", payment_id=2)
    assert r.json()["order_status"] == "PAID" and delivery.create_calls == 1
    assert pay_cb(client, oid, "SUCCEEDED", payment_id=2).json()["result"] == "ignored"
    assert delivery.create_calls == 1


def test_failed_callback_payment_unavailable_is_not_acknowledged(client, payment):
    oid = place(client).json()["id"]
    payment.down = True
    r = pay_cb(client, oid, "FAILED")
    assert r.status_code == 503 and status_of(oid) == "PENDING"


def test_lock_refreshes_identity_map(client):
    oid = place(client).json()["id"]
    with SessionLocal() as first, SessionLocal() as second:
        cached = first.get(Order, oid)
        assert cached.status == "PENDING"
        second.get(Order, oid).status = "PAID"
        second.commit()
        assert _lock_order(first, oid).status == "PAID"
