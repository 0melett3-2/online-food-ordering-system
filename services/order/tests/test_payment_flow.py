import pytest

from app.database import SessionLocal
from app.models import Order
from tests.conftest import ADMIN, CUSTOMER, INTERNAL, OTHER
from tests.test_orders import place


def status_of(order_id):
    with SessionLocal() as db:
        return db.get(Order, order_id).status


def pay_cb(client, order_id, status="SUCCEEDED", payment_id=1, headers=INTERNAL):
    return client.patch(f"/internal/orders/{order_id}/payment-status",
                        json={"status": status, "payment_id": payment_id}, headers=headers)


def delivery_cb(client, order_id, status):
    return client.patch(f"/internal/orders/{order_id}/delivery-status", json={"status": status}, headers=INTERNAL)


def paid_order(client):
    oid = place(client).json()["id"]
    assert pay_cb(client, oid).status_code == 200
    return oid


# ---------- tạo đơn kèm thanh toán ----------
def test_create_order_returns_checkout_url_and_asks_payment_for_total(client, payment):
    r = place(client)
    assert r.status_code == 201 and r.json()["checkout_url"].startswith("https://checkout.stripe.com/")
    assert payment.created == [(r.json()["id"], 2, 135000)]


def test_payment_down_keeps_pending_order_and_hints_retry(client, payment):
    payment.down = True
    r = place(client)
    assert r.status_code == 503 and r.json()["code"] == "PAYMENT_UNAVAILABLE"
    oid = r.json()["details"]["order_id"]
    assert r.json()["details"]["retry"] == f"POST /orders/{oid}/pay"
    assert status_of(oid) == "PENDING"
    payment.down = False
    r = client.post(f"/orders/{oid}/pay", headers=CUSTOMER)
    assert r.status_code == 200 and r.json()["checkout_url"]


# ---------- callback từ Payment ----------
def test_success_callback_marks_paid_and_creates_shipment(client, delivery):
    oid = place(client).json()["id"]
    r = pay_cb(client, oid)
    assert r.status_code == 200 and r.json() == {"order_status": "PAID", "result": "updated"}
    assert status_of(oid) == "PAID" and delivery.shipments[oid].status == "CREATED"


def test_failed_callback_marks_payment_failed_without_shipment(client, delivery, payment):
    oid = place(client).json()["id"]
    payment.sessions[oid].status = "FAILED"
    assert pay_cb(client, oid, "FAILED").json()["order_status"] == "PAYMENT_FAILED"
    assert delivery.shipments == {}


def test_duplicate_callback_is_ignored_and_creates_one_shipment(client, delivery):
    oid = paid_order(client)
    r = pay_cb(client, oid)
    assert r.status_code == 200 and r.json()["result"] == "ignored"
    assert delivery.create_calls == 1


def test_success_after_cancel_is_ignored_with_warning(client, caplog):
    oid = place(client).json()["id"]
    client.post(f"/orders/{oid}/cancel", headers=CUSTOMER)
    with caplog.at_level("WARNING"):
        r = pay_cb(client, oid)
    assert r.json() == {"order_status": "CANCELLED", "result": "ignored"}
    assert "THANH TOAN SAU KHI HUY" in caplog.text


def test_callback_validation_and_auth(client):
    oid = place(client).json()["id"]
    assert pay_cb(client, oid, headers={}).status_code == 403
    assert pay_cb(client, oid, "PENDING").status_code == 422
    assert client.patch(f"/internal/orders/{oid}/payment-status", json={"status": "FAILED"}, headers=INTERNAL).status_code == 422
    assert pay_cb(client, 9999).status_code == 404
    assert status_of(oid) == "PENDING"


def test_shipment_creation_retries_then_succeeds(client, delivery):
    delivery.create_failures = 2
    oid = place(client).json()["id"]
    pay_cb(client, oid)
    assert delivery.create_calls == 3 and oid in delivery.shipments


def test_shipment_failure_keeps_order_paid_and_tracking_self_heals(client, delivery, caplog):
    delivery.create_failures = 99
    oid = place(client).json()["id"]
    with caplog.at_level("ERROR"):
        assert pay_cb(client, oid).status_code == 200
    assert delivery.create_calls == 3 and status_of(oid) == "PAID"
    assert "SHIPMENT_CREATE_FAILED" in caplog.text
    delivery.create_failures = 0
    t = client.get(f"/orders/{oid}/tracking", headers=CUSTOMER).json()
    assert t["order_status"] == "PAID" and t["shipment"]["status"] == "CREATED"


# ---------- thanh toán lại ----------
def test_pay_again_after_failure_returns_to_pending(client, payment):
    oid = place(client).json()["id"]
    payment.sessions[oid].status = "FAILED"
    pay_cb(client, oid, "FAILED")
    r = client.post(f"/orders/{oid}/pay", headers=CUSTOMER)
    assert r.status_code == 200 and r.json()["status"] == "PENDING" and r.json()["checkout_url"]
    assert status_of(oid) == "PENDING" and len(payment.created) == 2


def test_pay_on_pending_returns_session_without_state_change(client):
    oid = place(client).json()["id"]
    r = client.post(f"/orders/{oid}/pay", headers=CUSTOMER)
    assert r.status_code == 200 and r.json()["status"] == "PENDING"


@pytest.mark.parametrize("final", ["PAID", "CANCELLED"])
def test_pay_rejected_when_not_payable(client, final):
    oid = place(client).json()["id"]
    if final == "PAID":
        pay_cb(client, oid)
    else:
        client.post(f"/orders/{oid}/cancel", headers=CUSTOMER)
    r = client.post(f"/orders/{oid}/pay", headers=CUSTOMER)
    assert r.status_code == 409 and r.json()["code"] == "ORDER_NOT_PAYABLE"


def test_pay_permissions(client):
    oid = place(client).json()["id"]
    assert client.post(f"/orders/{oid}/pay", headers=OTHER).status_code == 404
    assert client.post(f"/orders/{oid}/pay", headers=ADMIN).status_code == 403
    assert client.post(f"/orders/{oid}/pay").status_code == 401


# ---------- hủy đơn ----------
def test_cancel_pending_order_expires_payment(client, payment):
    oid = place(client).json()["id"]
    r = client.post(f"/orders/{oid}/cancel", headers=CUSTOMER)
    assert r.status_code == 200 and r.json()["status"] == "CANCELLED"
    assert payment.expired == [oid] and status_of(oid) == "CANCELLED"


def test_cancel_paid_order_is_409(client, payment):
    oid = paid_order(client)
    r = client.post(f"/orders/{oid}/cancel", headers=CUSTOMER)
    assert r.status_code == 409 and r.json()["code"] == "ORDER_NOT_CANCELLABLE"
    assert payment.expired == [] and status_of(oid) == "PAID"


def test_cancel_when_customer_just_paid_is_409_and_order_kept(client, payment):
    oid = place(client).json()["id"]
    payment.paid = True
    r = client.post(f"/orders/{oid}/cancel", headers=CUSTOMER)
    assert r.status_code == 409 and r.json()["code"] == "PAYMENT_ALREADY_COMPLETED"
    assert status_of(oid) == "PENDING"


def test_cancel_when_payment_down_does_not_cancel(client, payment):
    oid = place(client).json()["id"]
    payment.down = True
    assert client.post(f"/orders/{oid}/cancel", headers=CUSTOMER).status_code == 503
    assert status_of(oid) == "PENDING"


def test_cancel_twice_and_permissions(client):
    oid = place(client).json()["id"]
    assert client.post(f"/orders/{oid}/cancel", headers=OTHER).status_code == 404
    assert client.post(f"/orders/{oid}/cancel", headers=ADMIN).status_code == 403
    assert client.post(f"/orders/{oid}/cancel", headers=CUSTOMER).status_code == 200
    assert client.post(f"/orders/{oid}/cancel", headers=CUSTOMER).status_code == 409
    assert client.post("/orders/9999/cancel", headers=CUSTOMER).status_code == 404


# ---------- callback giao hàng ----------
def test_delivery_flow_to_completed(client):
    oid = paid_order(client)
    assert delivery_cb(client, oid, "DELIVERING").json()["order_status"] == "DELIVERING"
    assert delivery_cb(client, oid, "DELIVERING").json()["result"] == "ignored"
    assert delivery_cb(client, oid, "DELIVERED").json() == {"order_status": "COMPLETED", "result": "updated"}
    assert delivery_cb(client, oid, "DELIVERED").json()["result"] == "ignored"


def test_delivered_without_delivering_catches_up(client):
    oid = paid_order(client)
    assert delivery_cb(client, oid, "DELIVERED").json()["order_status"] == "COMPLETED"


@pytest.mark.parametrize("status", ["DELIVERING", "DELIVERED"])
def test_delivery_callback_on_unpaid_or_cancelled_is_ignored(client, status):
    oid = place(client).json()["id"]
    assert delivery_cb(client, oid, status).json() == {"order_status": "PENDING", "result": "ignored"}
    client.post(f"/orders/{oid}/cancel", headers=CUSTOMER)
    assert delivery_cb(client, oid, status).json()["order_status"] == "CANCELLED"


def test_delivery_callback_validation(client):
    oid = paid_order(client)
    assert delivery_cb(client, oid, "CREATED").status_code == 422
    assert delivery_cb(client, 9999, "DELIVERING").status_code == 404
    assert client.patch(f"/internal/orders/{oid}/delivery-status", json={"status": "DELIVERING"}).status_code == 403


# ---------- tracking ----------
def test_tracking_before_payment_has_no_shipment(client, delivery):
    oid = place(client).json()["id"]
    r = client.get(f"/orders/{oid}/tracking", headers=CUSTOMER)
    assert r.status_code == 200 and r.json() == {"order_id": oid, "order_status": "PENDING", "shipment": None}


def test_tracking_shows_shipment_and_history(client):
    oid = paid_order(client)
    t = client.get(f"/orders/{oid}/tracking", headers=CUSTOMER).json()
    assert t["order_status"] == "PAID"
    assert t["shipment"]["distance_km"] == 5 and t["shipment"]["shipping_fee"] == 20000
    assert [e["status"] for e in t["shipment"]["events"]] == ["CREATED"]
    assert client.get(f"/orders/{oid}/tracking", headers=ADMIN).status_code == 200


def test_tracking_permissions_and_delivery_down(client, delivery):
    oid = paid_order(client)
    assert client.get(f"/orders/{oid}/tracking", headers=OTHER).status_code == 404
    assert client.get(f"/orders/{oid}/tracking").status_code == 401
    delivery.down = True
    assert client.get(f"/orders/{oid}/tracking", headers=CUSTOMER).status_code == 503
