"""Regression coverage for payment lifecycle, uncertainty and delayed callbacks."""
import json
from datetime import datetime, timedelta, timezone

from app.database import SessionLocal
from app.models import Payment, PaymentCancellation
from tests.conftest import INTERNAL
from tests.test_payments import create, event, hook, row


def test_paid_on_stripe_before_webhook_never_replaced(client, stripe, order):
    create(client)
    stripe.pay("cs_test_1")
    with SessionLocal() as db:
        db.get(Payment, 1).expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
    assert create(client).status_code == 409
    assert len(stripe.created) == 1 and row().status == "PENDING"
    assert hook(client, event("paid-late", "checkout.session.completed", "cs_test_1")).status_code == 200
    assert row().status == "SUCCEEDED" and order.calls == [(12, 1, "SUCCEEDED")]


def test_uncertain_stripe_state_does_not_create_replacement(client, stripe, monkeypatch):
    from app.errors import BadGatewayError
    create(client)
    def fail(_):
        raise BadGatewayError("Stripe unavailable", code="STRIPE_ERROR")
    monkeypatch.setattr(stripe, "retrieve_session", fail)
    assert create(client).status_code == 502
    assert row().status == "PENDING" and len(stripe.created) == 1


def test_timeout_after_remote_create_reuses_identical_params(client, stripe):
    stripe.timeout_after_create = True
    assert create(client).status_code == 502
    saved = row()
    assert saved.stripe_session_id is None and saved.stripe_create_params
    params = json.loads(saved.stripe_create_params)
    assert len(stripe.created) == 1 and stripe.created[0] == params
    r = create(client)
    assert r.status_code == 200 and r.json()["payment_id"] == saved.id
    assert row().stripe_session_id == "cs_test_1" and len(stripe.created) == 1


def test_early_webhook_recovers_session_from_durable_metadata(client, stripe, order):
    stripe.timeout_after_create = True
    assert create(client).status_code == 502
    stripe.pay("cs_test_1")
    payload = json.loads(event("early", "checkout.session.completed", "cs_test_1"))
    payload["data"]["object"].update(metadata={"order_id": "12", "payment_id": str(row().id),
                                                "attempt_key": json.loads(row().stripe_create_params)["idempotency_key"]},
                                      amount_total=135000, currency="vnd")
    assert hook(client, json.dumps(payload).encode()).status_code == 200
    assert row().stripe_session_id == "cs_test_1" and row().status == "SUCCEEDED"
    assert order.calls == [(12, 1, "SUCCEEDED")]
    assert create(client).status_code == 409


def test_old_failed_callback_retry_not_forwarded_after_new_attempt(client, stripe, order):
    create(client)
    stripe.sessions["cs_test_1"].status = "expired"
    order.fail = True
    payload = event("expired-old", "checkout.session.expired", "cs_test_1", "unpaid")
    assert hook(client, payload).status_code == 500
    assert create(client).json()["payment_id"] == 2
    order.fail = False
    assert hook(client, payload).status_code == 200
    assert order.calls == [(12, 1, "FAILED")]  # no stale second notification
    assert row().status == "PENDING"


def test_cancel_fence_blocks_delayed_create_even_if_no_payment_exists(client, stripe):
    assert client.post("/internal/payments/12/expire", headers=INTERNAL).status_code == 200
    assert create(client).json()["code"] == "PAYMENT_ORDER_CANCELLED"
    assert not stripe.created
    with SessionLocal() as db:
        assert db.get(PaymentCancellation, 12) is not None


def test_cancel_recovers_uncertain_create_and_closes_it(client, stripe):
    stripe.timeout_after_create = True
    assert create(client).status_code == 502
    assert client.post("/internal/payments/12/expire", headers=INTERNAL).status_code == 200
    assert stripe.expired == ["cs_test_1"] and len(stripe.created) == 1
    assert row().status == "CANCELLED"
    assert create(client).status_code == 409


def test_complete_unpaid_requires_reconciliation_not_new_session(client, stripe):
    create(client)
    stripe.sessions["cs_test_1"].status = "complete"
    assert create(client).status_code == 503
    assert client.post("/internal/payments/12/expire", headers=INTERNAL).status_code == 503
    assert len(stripe.created) == 1 and row().status == "PENDING"


def test_old_unknown_attempt_fails_closed(client, stripe):
    stripe.timeout_after_create = True
    assert create(client).status_code == 502
    with SessionLocal() as db:
        db.get(Payment, 1).created_at = datetime.now(timezone.utc) - timedelta(hours=24)
        db.commit()
    assert create(client).json()["code"] == "PAYMENT_RECONCILIATION_REQUIRED"
    assert len(stripe.created) == 1


def test_current_snapshot_internal_only(client):
    create(client)
    url = "/internal/payments/12/current"
    assert client.get(url).status_code == 403
    assert client.get(url, headers=INTERNAL).json() == {"payment_id": 1, "status": "PENDING"}
    client.post("/internal/payments/12/expire", headers=INTERNAL)
    assert client.get(url, headers=INTERNAL).json()["status"] == "CANCELLED"


def test_signed_payment_wrong_amount_does_not_settle(client, order):
    create(client)
    payload = json.loads(event("wrong-amount", "checkout.session.completed", "cs_test_1"))
    payload["data"]["object"].update(amount_total=1, currency="vnd")
    assert hook(client, json.dumps(payload).encode()).status_code == 500
    assert row().status == "PENDING" and not order.calls


def test_legacy_cancelled_but_paid_session_blocks_replacement(client, stripe):
    create(client)
    stripe.pay("cs_test_1")
    with SessionLocal() as db:
        p = db.get(Payment, 1)
        p.status = "CANCELLED"
        p.stripe_create_params = None  # pre-upgrade data
        db.commit()
    assert create(client).status_code == 409
    assert client.post("/internal/payments/12/expire", headers=INTERNAL).status_code == 409
    assert len(stripe.created) == 1


def test_legacy_cancelled_still_open_is_closed_before_replacement(client, stripe):
    create(client)
    with SessionLocal() as db:
        p = db.get(Payment, 1)
        p.status = "CANCELLED"
        p.stripe_create_params = None
        db.commit()
    assert create(client).status_code == 201
    assert stripe.sessions["cs_test_1"].status == "expired"
    assert stripe.sessions["cs_test_2"].status == "open"


def test_webhook_with_wrong_attempt_key_cannot_bind_unknown_session(client, stripe, order):
    stripe.timeout_after_create = True
    assert create(client).status_code == 502
    payload = json.loads(event("wrong-key", "checkout.session.completed", "cs_other"))
    payload["data"]["object"].update(metadata={"order_id": "12", "payment_id": "1", "attempt_key": "other"})
    assert hook(client, json.dumps(payload).encode()).json()["result"] == "unknown_session"
    assert row().stripe_session_id is None and row().status == "PENDING" and not order.calls


def test_stripe_adapter_forwards_idempotency_key_and_attempt_metadata(monkeypatch):
    from types import SimpleNamespace
    from app.clients import stripe_gateway
    seen = {}
    def create_session(*, params, options):
        seen.update(params=params, options=options)
        return {"id": "cs_test_mock", "url": "https://checkout.stripe.com/cs_test_mock",
                "status": "open", "payment_status": "unpaid", "expires_at": 2000000000}
    fake = SimpleNamespace(v1=SimpleNamespace(checkout=SimpleNamespace(sessions=SimpleNamespace(create=create_session))))
    monkeypatch.setattr(stripe_gateway.stripe, "StripeClient", lambda *a, **kw: fake)
    monkeypatch.setattr(stripe_gateway.stripe, "RequestsClient", lambda **kw: object(), raising=False)
    gateway = stripe_gateway.StripeGateway("sk_test_fake", "whsec_fake")
    result = gateway.create_session(order_id=12, payment_id=1, unit_amount=135000,
                                    currency="vnd", success_url="http://example.test/success",
                                    cancel_url="http://example.test/cancel", expires_at=2000000000,
                                    idempotency_key="stable-key")
    assert result.id == "cs_test_mock"
    assert seen["options"] == {"idempotency_key": "stable-key"}
    assert seen["params"]["metadata"]["attempt_key"] == "stable-key"
    assert seen["params"]["allowed_payment_method_types"] == ["card"]

