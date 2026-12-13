import pytest

from app.database import SessionLocal
from app.models import Order, OrderItem
from tests.conftest import ADMIN, CUSTOMER, OTHER

ADDRESS = "19 Nguyen Huu Tho, Quan 7"


def place(client, items=None, headers=CUSTOMER, address=ADDRESS, **extra):
    body = {"items": items or [{"menu_item_id": 1, "quantity": 2}, {"menu_item_id": 2, "quantity": 1}],
            "delivery_address": address, **extra}
    return client.post("/orders", json=body, headers=headers)


def count_orders():
    with SessionLocal() as db:
        return db.query(Order).count()


# ---------- tạo đơn thành công ----------
def test_create_order_calculates_totals_and_snapshots(client, delivery):
    r = place(client, note="  it hanh  ")
    assert r.status_code == 201, r.text
    o = r.json()
    assert o["status"] == "PENDING" and o["user_id"] == 2 and o["restaurant_id"] == 1
    assert o["subtotal"] == 2 * 55000 + 5000 == 115000
    assert o["shipping_fee"] == 20000 and o["total_amount"] == 135000
    assert o["checkout_url"].startswith("https://checkout.stripe.com/")
    assert o["note"] == "it hanh"
    assert [(i["menu_item_id"], i["item_name"], i["unit_price"], i["quantity"]) for i in o["items"]] == [
        (1, "Pho tai", 55000, 2), (2, "Quay", 5000, 1)]
    assert delivery.calls == [ADDRESS]


def test_snapshot_survives_price_change_at_restaurant(client, restaurant):
    order_id = place(client).json()["id"]
    restaurant.items[1] = restaurant.items[1].model_copy(update={"price": 99000, "name": "Doi ten"})
    o = client.get(f"/orders/{order_id}", headers=CUSTOMER).json()
    assert o["items"][0]["unit_price"] == 55000 and o["items"][0]["item_name"] == "Pho tai"
    assert o["subtotal"] == 115000
    # đơn mới lấy giá mới
    assert place(client).json()["items"][0]["unit_price"] == 99000


def test_client_cannot_set_price_or_status(client):
    r = client.post("/orders", json={
        "items": [{"menu_item_id": 1, "quantity": 1, "unit_price": 1, "price": 1}],
        "delivery_address": ADDRESS, "status": "PAID", "total_amount": 1, "shipping_fee": 0, "user_id": 99,
    }, headers=CUSTOMER)
    o = r.json()
    assert r.status_code == 201
    assert o["status"] == "PENDING" and o["total_amount"] == 75000 and o["user_id"] == 2


# ---------- quyền ----------
def test_only_customer_can_create(client):
    assert place(client, headers={}).status_code == 401
    assert place(client, headers=ADMIN).status_code == 403
    # kiểm tra quyền chạy trước kiểm tra dữ liệu
    assert client.post("/orders", json={}, headers=ADMIN).status_code == 403
    assert count_orders() == 0


# ---------- kiểm tra đầu vào ----------
@pytest.mark.parametrize(
    "body",
    [
        {},
        {"items": [], "delivery_address": ADDRESS},
        {"items": [{"menu_item_id": 1, "quantity": 0}], "delivery_address": ADDRESS},
        {"items": [{"menu_item_id": 1, "quantity": 21}], "delivery_address": ADDRESS},
        {"items": [{"menu_item_id": 0, "quantity": 1}], "delivery_address": ADDRESS},
        {"items": [{"menu_item_id": "abc", "quantity": 1}], "delivery_address": ADDRESS},
        {"items": [{"menu_item_id": 1, "quantity": 1.5}], "delivery_address": ADDRESS},
        {"items": [{"menu_item_id": 1, "quantity": 1}, {"menu_item_id": 1, "quantity": 2}], "delivery_address": ADDRESS},
        {"items": [{"menu_item_id": i, "quantity": 1} for i in range(1, 22)], "delivery_address": ADDRESS},
        {"items": [{"menu_item_id": 1, "quantity": 1}], "delivery_address": "abc"},
        {"items": [{"menu_item_id": 1, "quantity": 1}], "delivery_address": "    "},
        {"items": [{"menu_item_id": 1, "quantity": 1}], "delivery_address": "x" * 256},
        {"items": [{"menu_item_id": 1, "quantity": 1}], "delivery_address": ADDRESS, "note": "x" * 256},
    ],
)
def test_validation_errors(client, body, restaurant):
    r = client.post("/orders", json=body, headers=CUSTOMER)
    assert r.status_code == 422 and r.json()["code"] == "VALIDATION_ERROR"
    assert restaurant.calls == [] and count_orders() == 0  # không gọi service khác khi dữ liệu sai


# ---------- quy tắc nghiệp vụ ----------
def test_unknown_item_is_422(client):
    r = place(client, items=[{"menu_item_id": 1, "quantity": 1}, {"menu_item_id": 999, "quantity": 1}])
    assert r.status_code == 422 and r.json()["code"] == "MENU_ITEM_NOT_FOUND"
    assert r.json()["details"] == {"missing_ids": [999]}
    assert count_orders() == 0


def test_items_from_two_restaurants_is_422(client):
    r = place(client, items=[{"menu_item_id": 1, "quantity": 1}, {"menu_item_id": 3, "quantity": 1}])
    assert r.status_code == 422 and r.json()["code"] == "MIXED_RESTAURANTS"
    assert r.json()["details"] == {"restaurant_ids": [1, 2]}
    assert count_orders() == 0


def test_out_of_stock_item_is_409(client):
    r = place(client, items=[{"menu_item_id": 1, "quantity": 1}, {"menu_item_id": 4, "quantity": 1}])
    assert r.status_code == 409 and r.json()["code"] == "ITEM_UNAVAILABLE"
    assert r.json()["details"]["items"] == [{"menu_item_id": 4, "name": "Mon het hang", "reason": "out_of_stock"}]
    assert count_orders() == 0


def test_inactive_restaurant_is_409(client):
    r = place(client, items=[{"menu_item_id": 5, "quantity": 1}])
    assert r.status_code == 409 and r.json()["details"]["items"][0]["reason"] == "restaurant_inactive"


def test_order_total_cap(client, delivery):
    r = place(client, items=[{"menu_item_id": 6, "quantity": 1}])  # 99.990.000 + 20.000 > 100.000.000
    assert r.status_code == 422 and r.json()["code"] == "ORDER_TOTAL_TOO_LARGE"
    assert count_orders() == 0
    delivery.fee = 10000  # đúng bằng mức tối đa thì vẫn được
    assert place(client, items=[{"menu_item_id": 6, "quantity": 1}]).status_code == 201


# ---------- lỗi service phía dưới ----------
def test_restaurant_down_returns_503_and_creates_nothing(client, restaurant):
    restaurant.down = True
    r = place(client)
    assert r.status_code == 503 and r.json()["code"] == "UPSTREAM_UNAVAILABLE"
    assert r.json()["details"]["target"] == "restaurant"
    assert count_orders() == 0


def test_delivery_down_returns_503_and_creates_nothing(client, delivery):
    delivery.down = True
    r = place(client)
    assert r.status_code == 503 and r.json()["details"]["target"] == "delivery"
    assert count_orders() == 0


def test_recovers_after_outage(client, restaurant):
    restaurant.down = True
    assert place(client).status_code == 503
    restaurant.down = False
    assert place(client).status_code == 201 and count_orders() == 1


# ---------- xem đơn ----------
def test_get_order_owner_admin_and_others(client):
    oid = place(client).json()["id"]
    assert client.get(f"/orders/{oid}", headers=CUSTOMER).status_code == 200
    assert client.get(f"/orders/{oid}", headers=ADMIN).status_code == 200
    r = client.get(f"/orders/{oid}", headers=OTHER)
    assert r.status_code == 404 and r.json()["code"] == "ORDER_NOT_FOUND"  # không lộ đơn có tồn tại
    assert client.get(f"/orders/{oid}").status_code == 401
    assert client.get("/orders/999999", headers=CUSTOMER).status_code == 404
    assert client.get("/orders/abc", headers=CUSTOMER).status_code == 422


def test_list_scopes_by_role_newest_first(client):
    a1 = place(client).json()["id"]
    b1 = place(client, headers=OTHER).json()["id"]
    a2 = place(client).json()["id"]
    mine = client.get("/orders", headers=CUSTOMER).json()
    assert [o["id"] for o in mine["items"]] == [a2, a1] and mine["total"] == 2
    assert [o["id"] for o in client.get("/orders", headers=OTHER).json()["items"]] == [b1]
    assert [o["id"] for o in client.get("/orders", headers=ADMIN).json()["items"]] == [a2, b1, a1]
    assert client.get("/orders").status_code == 401


def test_list_filter_and_pagination(client):
    ids = [place(client).json()["id"] for _ in range(3)]
    with SessionLocal() as db:
        db.get(Order, ids[0]).status = "PAID"
        db.commit()
    assert [o["id"] for o in client.get("/orders?status=PAID", headers=CUSTOMER).json()["items"]] == [ids[0]]
    assert client.get("/orders?status=PENDING", headers=CUSTOMER).json()["total"] == 2
    assert client.get("/orders?status=NOPE", headers=CUSTOMER).status_code == 422
    page = client.get("/orders?page=2&page_size=2", headers=CUSTOMER).json()
    assert page["total"] == 3 and len(page["items"]) == 1 and page["items"][0]["id"] == ids[0]
    assert client.get("/orders?page_size=101", headers=CUSTOMER).status_code == 422


# ---------- dữ liệu và metric ----------
def test_order_rows_are_stored_with_items(client):
    oid = place(client).json()["id"]
    with SessionLocal() as db:
        assert db.query(OrderItem).filter_by(order_id=oid).count() == 2


def _metric(client, name):
    for line in client.get("/metrics").text.splitlines():
        if line.startswith(name + " ") or line.startswith(name + "{"):
            return float(line.rsplit(" ", 1)[1])
    return 0.0


def test_metrics_count_created_orders(client):
    before = _metric(client, "orders_created_total")
    place(client)
    place(client, headers=OTHER)
    assert _metric(client, "orders_created_total") == before + 2
    assert 'order_status_transitions_total{to_status="PENDING"}' in client.get("/metrics").text
