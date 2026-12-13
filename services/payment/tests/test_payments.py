import hashlib
import hmac
import json
import time

from app.clients.stripe_gateway import SignatureError, StripeGateway
from app.database import SessionLocal
from app.models import Payment, PaymentEvent
from tests.conftest import ADMIN, CUSTOMER, INTERNAL, OTHER


def create(client, order_id=12, user_id=2, amount=135000):
    return client.post("/internal/payments", json={"order_id": order_id, "user_id": user_id, "amount": amount},
                       headers=INTERNAL)


def event(event_id, kind, session_id, payment_status="paid"):
    return json.dumps({"id": event_id, "type": kind,
                       "data": {"object": {"id": session_id, "payment_status": payment_status}}}).encode()


def hook(client, payload, signature="valid"):
    headers = {"Stripe-Signature": signature} if signature is not None else {}
    return client.post("/payments/webhook/stripe", content=payload, headers=headers)


def row(order_id=12):
    with SessionLocal() as db:
        return db.query(Payment).filter(Payment.order_id == order_id).order_by(Payment.id.desc()).first()


# ---------- tạo phiên ----------
def test_create_payment_makes_stripe_session(client, stripe):
    r = create(client)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["status"] == "PENDING" and body["checkout_url"].startswith("https://checkout.stripe.com/")
    kw = stripe.created[0]
    assert kw["unit_amount"] == 135000 and kw["currency"] == "vnd" and kw["order_id"] == 12
    assert "session_id={CHECKOUT_SESSION_ID}" in kw["success_url"] and "cancelled=1" in kw["cancel_url"]
    assert row().stripe_session_id == "cs_test_1"


def test_create_payment_returns_open_session_instead_of_new(client, stripe):
    first = create(client).json()
    r = create(client)
    assert r.status_code == 200
    assert r.json()["payment_id"] == first["payment_id"] and len(stripe.created) == 1


def test_create_payment_requires_internal_key_and_valid_body(client):
    assert client.post("/internal/payments", json={"order_id": 1, "user_id": 1, "amount": 1000}).status_code == 403
    for bad in ({"order_id": 1, "user_id": 1, "amount": 0}, {"order_id": 0, "user_id": 1, "amount": 5}, {}):
        assert client.post("/internal/payments", json=bad, headers=INTERNAL).status_code == 422


def test_stripe_error_preserves_recoverable_attempt(client, stripe):
    stripe.fail_create = True
    r = create(client)
    assert r.status_code == 502 and r.json()["code"] == "STRIPE_ERROR"
    assert row().status == "PENDING" and row().stripe_session_id is None
    assert row().stripe_create_params
    stripe.fail_create = False
    assert create(client).status_code == 200
    assert row().stripe_session_id == "cs_test_1"


def test_usd_fallback_conversion(client, stripe, monkeypatch):
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "payment_currency", "usd")
    create(client, amount=135000)
    assert stripe.created[0]["currency"] == "usd" and stripe.created[0]["unit_amount"] == 540  # 135000/25000*100
    create(client, order_id=13, amount=5000)
    assert stripe.created[1]["unit_amount"] == 50  # chạm mức tối thiểu 50 cent


def test_expired_pending_session_is_replaced(client, stripe):
    create(client)
    with SessionLocal() as db:
        from datetime import datetime, timedelta, timezone
        p = db.query(Payment).first()
        p.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        db.commit()
    # Local time alone is not authoritative: open Stripe session must be reused.
    assert create(client).json()["payment_id"] == 1
    stripe.sessions["cs_test_1"].status = "expired"
    r = create(client)
    assert r.status_code == 201 and r.json()["payment_id"] == 2
    with SessionLocal() as db:
        assert db.get(Payment, 1).status == "FAILED" and db.get(Payment, 2).status == "PENDING"
    assert len(stripe.created) == 2


def test_create_after_success_is_conflict(client, stripe):
    create(client)
    hook(client, event("evt_1", "checkout.session.completed", "cs_test_1"))
    r = create(client)
    assert r.status_code == 409 and r.json()["code"] == "PAYMENT_ALREADY_COMPLETED"


# ---------- webhook ----------
def test_completed_webhook_marks_paid_and_notifies_order(client, order):
    create(client)
    r = hook(client, event("evt_1", "checkout.session.completed", "cs_test_1"))
    assert r.status_code == 200 and r.json()["payment_status"] == "SUCCEEDED"
    assert row().status == "SUCCEEDED" and order.calls == [(12, 1, "SUCCEEDED")]
    with SessionLocal() as db:
        ev = db.query(PaymentEvent).one()
        assert ev.processed is True and ev.processed_at is not None


def test_expired_webhook_marks_failed(client, order):
    create(client)
    hook(client, event("evt_1", "checkout.session.expired", "cs_test_1", payment_status="unpaid"))
    assert row().status == "FAILED" and order.calls == [(12, 1, "FAILED")]


def test_duplicate_event_is_ignored(client, order):
    create(client)
    payload = event("evt_1", "checkout.session.completed", "cs_test_1")
    assert hook(client, payload).status_code == 200
    r = hook(client, payload)
    assert r.status_code == 200 and r.json()["result"] == "duplicate"
    assert len(order.calls) == 1
    with SessionLocal() as db:
        assert db.query(PaymentEvent).count() == 1


def test_bad_signature_rejected_and_nothing_changes(client, order):
    create(client)
    assert hook(client, event("evt_1", "checkout.session.completed", "cs_test_1"), signature="sai").status_code == 400
    assert hook(client, event("evt_1", "checkout.session.completed", "cs_test_1"), signature=None).status_code == 400
    assert row().status == "PENDING" and order.calls == []


def test_malformed_payload_is_400(client):
    assert hook(client, b"khong phai json").status_code == 400
    assert hook(client, b'{"id": "e"}').status_code == 400


def test_unhandled_event_type_and_unpaid_completed_are_ignored(client, order):
    create(client)
    r = hook(client, event("evt_1", "charge.refunded", "cs_test_1"))
    assert r.status_code == 200 and r.json()["result"] == "ignored"
    r = hook(client, event("evt_2", "checkout.session.completed", "cs_test_1", payment_status="unpaid"))
    assert r.json()["result"] == "ignored"
    assert row().status == "PENDING" and order.calls == []


def test_unknown_session_is_acknowledged(client, order):
    r = hook(client, event("evt_1", "checkout.session.completed", "cs_khong_co"))
    assert r.status_code == 200 and r.json()["result"] == "unknown_session" and order.calls == []


def test_order_unreachable_returns_500_and_retry_still_reaches_order(client, order):
    """Lỗi cũ trong đặc tả: lần Stripe gửi lại phải báo tiếp cho Order dù payment đã SUCCEEDED."""
    create(client)
    payload = event("evt_1", "checkout.session.completed", "cs_test_1")
    order.fail = True
    assert hook(client, payload).status_code == 500
    assert row().status == "SUCCEEDED"            # đã lưu kết quả
    with SessionLocal() as db:
        assert db.query(PaymentEvent).one().processed is False
    order.fail = False
    r = hook(client, payload)                      # Stripe gửi lại
    assert r.status_code == 200
    assert order.calls == [(12, 1, "SUCCEEDED"), (12, 1, "SUCCEEDED")]  # Order cuối cùng cũng được báo
    with SessionLocal() as db:
        assert db.query(PaymentEvent).one().processed is True
    assert hook(client, payload).json()["result"] == "duplicate" and len(order.calls) == 2


def test_late_expired_event_does_not_override_success(client, order):
    create(client)
    hook(client, event("evt_1", "checkout.session.completed", "cs_test_1"))
    r = hook(client, event("evt_2", "checkout.session.expired", "cs_test_1", payment_status="unpaid"))
    assert r.status_code == 200 and row().status == "SUCCEEDED"
    assert all(c[2] == "SUCCEEDED" for c in order.calls)


def test_event_for_cancelled_payment_is_skipped_without_notifying(client, stripe, order):
    create(client)
    client.post("/internal/payments/12/expire", headers=INTERNAL)
    r = hook(client, event("evt_1", "checkout.session.expired", "cs_test_1", payment_status="unpaid"))
    assert r.status_code == 200 and row().status == "CANCELLED" and order.calls == []


def test_paid_after_cancel_is_recorded_and_reported(client, order, caplog):
    create(client)
    client.post("/internal/payments/12/expire", headers=INTERNAL)
    with caplog.at_level("WARNING"):
        r = hook(client, event("evt_1", "checkout.session.completed", "cs_test_1"))
    assert r.status_code == 200 and row().status == "SUCCEEDED"
    assert order.calls == [(12, 1, "SUCCEEDED")]
    assert "THANH TOAN SAU KHI HUY" in caplog.text


# ---------- hết hạn khi hủy đơn ----------
def test_expire_cancels_open_session(client, stripe):
    create(client)
    r = client.post("/internal/payments/12/expire", headers=INTERNAL)
    assert r.status_code == 200 and r.json() == {"result": "cancelled"}
    assert row().status == "CANCELLED" and stripe.expired == ["cs_test_1"]


def test_expire_without_payment_is_nothing_to_expire(client):
    r = client.post("/internal/payments/99/expire", headers=INTERNAL)
    assert r.status_code == 200 and r.json() == {"result": "nothing_to_expire"}


def test_expire_when_customer_just_paid_is_conflict(client, stripe):
    create(client)
    stripe.pay("cs_test_1")  # Stripe đã thu tiền nhưng webhook chưa tới
    r = client.post("/internal/payments/12/expire", headers=INTERNAL)
    assert r.status_code == 409 and r.json()["code"] == "PAYMENT_ALREADY_COMPLETED"
    assert row().status == "PENDING"  # nguồn sự thật vẫn là webhook


def test_expire_after_webhook_success_is_conflict(client):
    create(client)
    hook(client, event("evt_1", "checkout.session.completed", "cs_test_1"))
    assert client.post("/internal/payments/12/expire", headers=INTERNAL).status_code == 409


def test_expire_stripe_down_keeps_payment_pending(client, stripe):
    create(client)
    stripe.fail_expire = True
    assert client.post("/internal/payments/12/expire", headers=INTERNAL).status_code == 502
    assert row().status == "PENDING"


# ---------- xem ----------
def test_get_payment_owner_admin_and_others(client):
    create(client)
    assert client.get("/payments/order/12", headers=CUSTOMER).json()["status"] == "PENDING"
    assert client.get("/payments/order/12", headers=ADMIN).status_code == 200
    assert client.get("/payments/order/12", headers=OTHER).status_code == 404
    assert client.get("/payments/order/99", headers=CUSTOMER).status_code == 404
    assert client.get("/payments/order/12").status_code == 401


def test_return_page_shows_state_without_changing_it(client, stripe):
    create(client)
    stripe.pay("cs_test_1")
    r = client.get("/payments/return?order_id=12&session_id=cs_test_1")
    assert r.status_code == 200 and "không xác nhận giao dịch" in r.text
    assert row().status == "PENDING"
    assert client.get("/payments/return?order_id=12&cancelled=1").text == r.text
    assert client.get("/payments/return?order_id=77").text == r.text
    assert r.headers["cache-control"] == "no-store"
    assert client.get("/payments/return").status_code == 422


# ---------- chữ ký thật ----------
def _sign(payload: bytes, secret: str, ts: int | None = None) -> str:
    ts = ts or int(time.time())
    mac = hmac.new(secret.encode(), f"{ts}.".encode() + payload, hashlib.sha256).hexdigest()
    return f"t={ts},v1={mac}"


def test_real_signature_verification():
    gw = StripeGateway("sk_test_x", "whsec_test")
    payload = b'{"id":"evt_1"}'
    gw.verify_webhook(payload, _sign(payload, "whsec_test"))
    for bad in (_sign(payload, "whsec_khac"), _sign(payload + b" ", "whsec_test"),
                _sign(payload, "whsec_test", ts=int(time.time()) - 3600), None, "", "rac"):
        try:
            gw.verify_webhook(payload, bad)
        except SignatureError:
            continue
        raise AssertionError(f"chữ ký sai vẫn được chấp nhận: {bad}")


def test_missing_webhook_secret_rejects_everything():
    gw = StripeGateway("sk_test_x", "")
    payload = b"{}"
    try:
        gw.verify_webhook(payload, _sign(payload, ""))
    except SignatureError:
        return
    raise AssertionError("không có secret mà vẫn chấp nhận")
