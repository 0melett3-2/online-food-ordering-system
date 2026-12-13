import pytest

from app.database import SessionLocal
from app.models import Shipment, ShipmentEvent
from app.services.shipping import distance_km
from tests.conftest import ADMIN, CUSTOMER, INTERNAL

ADDRESS = "19 Nguyen Huu Tho, Quan 7"


def create(client, order_id=12, address=ADDRESS):
    return client.post("/internal/shipments", json={"order_id": order_id, "address": address}, headers=INTERNAL)


def move(client, shipment_id, status, note=None, headers=ADMIN):
    body = {"status": status, **({"note": note} if note else {})}
    return client.patch(f"/shipments/{shipment_id}/status", json=body, headers=headers)


# ---------- tạo shipment ----------
def test_create_shipment_matches_quote_and_records_first_event(client):
    r = create(client)
    assert r.status_code == 201, r.text
    s = r.json()
    km = distance_km(ADDRESS)
    quote = client.post("/internal/shipping-fee", json={"address": ADDRESS}, headers=INTERNAL).json()
    assert s["order_id"] == 12 and s["status"] == "CREATED"
    assert (s["distance_km"], s["shipping_fee"]) == (km, quote["shipping_fee"]) == (quote["distance_km"], quote["shipping_fee"])
    assert [e["status"] for e in s["events"]] == ["CREATED"]


def test_create_shipment_is_idempotent(client):
    first = create(client).json()
    r = create(client)
    assert r.status_code == 200 and r.json()["id"] == first["id"]
    with SessionLocal() as db:
        assert db.query(Shipment).count() == 1 and db.query(ShipmentEvent).count() == 1


def test_create_validation_and_internal_key(client):
    assert client.post("/internal/shipments", json={"order_id": 1, "address": ADDRESS}).status_code == 403
    for bad in ({}, {"order_id": 0, "address": ADDRESS}, {"order_id": 1, "address": "abc"}, {"order_id": "x", "address": ADDRESS}):
        assert client.post("/internal/shipments", json=bad, headers=INTERNAL).status_code == 422


def test_get_by_order(client):
    assert client.get("/internal/shipments/order/12", headers=INTERNAL).status_code == 404
    create(client)
    r = client.get("/internal/shipments/order/12", headers=INTERNAL)
    assert r.status_code == 200 and r.json()["order_id"] == 12
    assert client.get("/internal/shipments/order/12").status_code == 403


# ---------- cập nhật trạng thái ----------
def test_full_flow_notifies_order_only_for_delivering_and_delivered(client, order):
    sid = create(client).json()["id"]
    r = move(client, sid, "PICKING_UP", note="Tai xe da nhan don")
    assert r.status_code == 200 and r.json() == {"id": sid, "status": "PICKING_UP", "order_sync": "NOT_REQUIRED"}
    assert order.calls == []
    assert move(client, sid, "DELIVERING").json()["order_sync"] == "OK"
    assert move(client, sid, "DELIVERED").json() == {"id": sid, "status": "DELIVERED", "order_sync": "OK"}
    assert order.calls == [(12, "DELIVERING"), (12, "DELIVERED")]
    s = client.get("/internal/shipments/order/12", headers=INTERNAL).json()
    assert [e["status"] for e in s["events"]] == ["CREATED", "PICKING_UP", "DELIVERING", "DELIVERED"]
    assert s["events"][1]["note"] == "Tai xe da nhan don"


@pytest.mark.parametrize("target", ["DELIVERING", "DELIVERED", "CREATED"])
def test_skipping_steps_is_conflict(client, target):
    sid = create(client).json()["id"]
    r = move(client, sid, target)
    assert r.status_code == 409 and r.json()["code"] == "INVALID_STATUS_TRANSITION"


def test_going_backwards_or_past_the_end_is_conflict(client, order):
    sid = create(client).json()["id"]
    for step in ("PICKING_UP", "DELIVERING", "DELIVERED"):
        move(client, sid, step)
    for bad in ("PICKING_UP", "CREATED"):
        assert move(client, sid, bad).status_code == 409
    order.calls.clear()
    # DELIVERED -> DELIVERED là gửi lại thông báo, không phải đi lùi
    assert move(client, sid, "DELIVERED").json()["order_sync"] == "OK" and order.calls == [(12, "DELIVERED")]
    with SessionLocal() as db:
        assert db.query(ShipmentEvent).count() == 4  # gửi lại không thêm sự kiện


def test_repeating_picking_up_is_conflict(client):
    sid = create(client).json()["id"]
    move(client, sid, "PICKING_UP")
    assert move(client, sid, "PICKING_UP").status_code == 409


def test_order_sync_failure_keeps_status_and_resend_retries(client, order):
    sid = create(client).json()["id"]
    move(client, sid, "PICKING_UP")
    order.fail = True
    r = move(client, sid, "DELIVERING")
    assert r.status_code == 200 and r.json() == {"id": sid, "status": "DELIVERING", "order_sync": "FAILED"}
    order.fail = False
    r = move(client, sid, "DELIVERING")  # gửi lại đúng trạng thái hiện tại
    assert r.status_code == 200 and r.json()["order_sync"] == "OK"
    assert order.calls[-1] == (12, "DELIVERING")


def test_update_unknown_or_invalid_status(client):
    assert move(client, 999, "PICKING_UP").status_code == 404
    sid = create(client).json()["id"]
    assert move(client, sid, "FLYING").status_code == 422
    assert client.patch(f"/shipments/{sid}/status", json={}, headers=ADMIN).status_code == 422
    assert move(client, sid, "PICKING_UP", note="x" * 256).status_code == 422


def test_update_requires_admin(client):
    sid = create(client).json()["id"]
    assert move(client, sid, "PICKING_UP", headers=CUSTOMER).status_code == 403
    assert move(client, sid, "PICKING_UP", headers={}).status_code == 401


# ---------- danh sách ----------
def test_list_filter_pagination_and_admin_only(client):
    ids = [create(client, order_id=i).json()["id"] for i in range(1, 6)]
    move(client, ids[0], "PICKING_UP")
    page = client.get("/shipments?page_size=2", headers=ADMIN).json()
    assert page["total"] == 5 and len(page["items"]) == 2 and page["items"][0]["id"] == ids[-1]
    only = client.get("/shipments?status=PICKING_UP", headers=ADMIN).json()
    assert only["total"] == 1 and only["items"][0]["id"] == ids[0]
    assert client.get("/shipments?status=BAD", headers=ADMIN).status_code == 422
    assert client.get("/shipments?page_size=101", headers=ADMIN).status_code == 422
    assert client.get("/shipments", headers=CUSTOMER).status_code == 403
    assert client.get("/shipments").status_code == 401


def test_metrics_count_shipments(client):
    create(client)
    text = client.get("/metrics").text
    assert "shipments_created_total" in text and 'shipment_status_updates_total{status="CREATED"}' in text
