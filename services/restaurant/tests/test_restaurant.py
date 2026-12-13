from app.database import SessionLocal
from app.models import MenuItem, Restaurant
from app.seed import run_seed
from tests.conftest import ADMIN, CUSTOMER, INTERNAL


def new_restaurant(client, name="Quan Thu", **extra):
    body = {"name": name, "address": "1 Duong Thu, Quan 1", "phone": "0281234567", **extra}
    r = client.post("/restaurants", json=body, headers=ADMIN)
    assert r.status_code == 201, r.text
    return r.json()


def new_item(client, restaurant_id, name="Mon Thu", price=30000, **extra):
    r = client.post(f"/restaurants/{restaurant_id}/menu-items", json={"name": name, "price": price, **extra}, headers=ADMIN)
    assert r.status_code == 201, r.text
    return r.json()


# ---------- dữ liệu mẫu ----------
def test_seed_creates_three_restaurants_with_five_items_each(client):
    page = client.get("/restaurants").json()
    assert page["total"] == 3 and [r["name"] for r in page["items"]][0] == "Phở Việt"
    for restaurant in page["items"]:
        menu = client.get(f"/restaurants/{restaurant['id']}/menu").json()
        assert len(menu) == 5 and all(i["price"] > 0 and i["is_available"] for i in menu)


def test_seed_is_idempotent(client):
    with SessionLocal() as db:
        run_seed(db)
        run_seed(db)
        assert db.query(Restaurant).count() == 3 and db.query(MenuItem).count() == 15


# ---------- xem công khai ----------
def test_list_is_public_ordered_and_paginated(client):
    r = client.get("/restaurants?page=2&page_size=2")
    body = r.json()
    assert r.status_code == 200
    assert body["total"] == 3 and body["page"] == 2 and body["page_size"] == 2 and len(body["items"]) == 1
    assert client.get("/restaurants?page_size=101").status_code == 422
    assert client.get("/restaurants?page=0").status_code == 422


def test_get_restaurant_and_not_found(client):
    assert client.get("/restaurants/1").json()["id"] == 1
    r = client.get("/restaurants/999999")
    assert r.status_code == 404 and r.json()["code"] == "RESTAURANT_NOT_FOUND"
    assert client.get("/restaurants/abc").status_code == 422


def test_menu_includes_unavailable_items_with_flag(client):
    item = client.get("/restaurants/1/menu").json()[0]
    client.patch(f"/menu-items/{item['id']}/availability", json={"is_available": False}, headers=ADMIN)
    menu = client.get("/restaurants/1/menu").json()
    assert len(menu) == 5
    assert next(i for i in menu if i["id"] == item["id"])["is_available"] is False
    assert client.get("/restaurants/999999/menu").status_code == 404


# ---------- nhà hàng ngừng hoạt động ----------
def deactivate(client, restaurant_id):
    r = client.get(f"/restaurants/{restaurant_id}", headers=ADMIN).json()
    body = {k: r[k] for k in ("name", "address", "phone")} | {"is_active": False}
    assert client.put(f"/restaurants/{restaurant_id}", json=body, headers=ADMIN).status_code == 200


def test_inactive_restaurant_is_hidden_from_public_but_visible_to_admin(client):
    deactivate(client, 1)
    # ẩn danh và customer: không thấy
    for headers in ({}, CUSTOMER):
        assert client.get("/restaurants", headers=headers).json()["total"] == 2
        assert client.get("/restaurants/1", headers=headers).status_code == 404
        assert client.get("/restaurants/1/menu", headers=headers).status_code == 404
    # customer thêm include_inactive vẫn không thấy
    assert client.get("/restaurants?include_inactive=true", headers=CUSTOMER).json()["total"] == 2
    assert client.get("/restaurants?include_inactive=true").json()["total"] == 2
    # admin: mặc định ẩn, thêm cờ thì thấy
    assert client.get("/restaurants", headers=ADMIN).json()["total"] == 2
    assert client.get("/restaurants?include_inactive=true", headers=ADMIN).json()["total"] == 3
    assert client.get("/restaurants/1", headers=ADMIN).status_code == 200
    assert len(client.get("/restaurants/1/menu", headers=ADMIN).json()) == 5


# ---------- quản trị nhà hàng ----------
def test_create_restaurant_requires_admin(client):
    body = {"name": "Quan A", "address": "1 Duong B"}
    assert client.post("/restaurants", json=body).status_code == 401
    assert client.post("/restaurants", json=body, headers=CUSTOMER).status_code == 403
    r = client.post("/restaurants", json=body, headers=ADMIN)
    assert r.status_code == 201
    assert r.json()["is_active"] is True and r.json()["phone"] is None


def test_create_restaurant_validation(client):
    ok = {"name": "Quan A", "address": "1 Duong B"}
    assert client.post("/restaurants", json={**ok, "name": "   "}, headers=ADMIN).status_code == 422
    assert client.post("/restaurants", json={**ok, "address": ""}, headers=ADMIN).status_code == 422
    assert client.post("/restaurants", json={**ok, "phone": "abc"}, headers=ADMIN).status_code == 422
    assert client.post("/restaurants", json={**ok, "name": "x" * 151}, headers=ADMIN).status_code == 422
    assert client.post("/restaurants", json={**ok, "name": "  Quan Trim  "}, headers=ADMIN).json()["name"] == "Quan Trim"


def test_update_restaurant(client):
    r = client.put("/restaurants/1", json={"name": "Moi", "address": "Dia chi moi", "phone": None, "is_active": True}, headers=ADMIN)
    assert r.status_code == 200 and r.json()["name"] == "Moi" and r.json()["phone"] is None
    assert client.put("/restaurants/1", json={"name": "Moi", "address": "x"}, headers=ADMIN).status_code == 422  # thiếu is_active
    assert client.put("/restaurants/999999", json={"name": "a", "address": "b", "is_active": True}, headers=ADMIN).status_code == 404
    assert client.put("/restaurants/1", json={"name": "a", "address": "b", "is_active": True}, headers=CUSTOMER).status_code == 403


# ---------- quản trị món ----------
def test_create_menu_item(client):
    restaurant = new_restaurant(client)
    item = new_item(client, restaurant["id"], price=42000, description="Ngon")
    assert item["restaurant_id"] == restaurant["id"] and item["is_available"] is True
    assert client.post("/restaurants/999999/menu-items", json={"name": "a", "price": 1000}, headers=ADMIN).status_code == 404
    assert client.post(f"/restaurants/{restaurant['id']}/menu-items", json={"name": "a", "price": 1000}, headers=CUSTOMER).status_code == 403


def test_menu_item_price_validation(client):
    for bad in (0, -5, 12.5, "abc", 100_000_001, None):
        r = client.post("/restaurants/1/menu-items", json={"name": "a", "price": bad}, headers=ADMIN)
        assert r.status_code == 422, bad
    assert client.post("/restaurants/1/menu-items", json={"name": "", "price": 1000}, headers=ADMIN).status_code == 422


def test_update_menu_item_keeps_restaurant(client):
    item = client.get("/restaurants/1/menu").json()[0]
    body = {"name": "Ten moi", "description": None, "price": 61000, "is_available": True, "restaurant_id": 3}
    r = client.put(f"/menu-items/{item['id']}", json=body, headers=ADMIN)
    assert r.status_code == 200 and r.json()["price"] == 61000
    assert r.json()["restaurant_id"] == 1  # không đổi được nhà hàng
    assert client.put("/menu-items/999999", json=body, headers=ADMIN).status_code == 404
    assert client.put(f"/menu-items/{item['id']}", json=body, headers=CUSTOMER).status_code == 403


def test_toggle_availability(client):
    item = client.get("/restaurants/1/menu").json()[0]
    url = f"/menu-items/{item['id']}/availability"
    assert client.patch(url, json={"is_available": False}, headers=CUSTOMER).status_code == 403
    assert client.patch(url, json={"is_available": False}).status_code == 401
    assert client.patch(url, json={"is_available": False}, headers=ADMIN).json()["is_available"] is False
    assert client.patch(url, json={"is_available": True}, headers=ADMIN).json()["is_available"] is True
    assert client.patch(url, json={}, headers=ADMIN).status_code == 422
    assert client.patch("/menu-items/999999/availability", json={"is_available": True}, headers=ADMIN).status_code == 404


# ---------- nội bộ: lookup cho Order ----------
def test_lookup_requires_internal_key(client):
    assert client.post("/internal/menu-items/lookup", json={"ids": [1]}).status_code == 403
    assert client.post("/internal/menu-items/lookup", json={"ids": [1]}, headers={"X-Internal-Key": "wrong"}).status_code == 403


def test_lookup_returns_found_and_missing(client):
    r = client.post("/internal/menu-items/lookup", json={"ids": [3, 1, 1, 9999]}, headers=INTERNAL)
    assert r.status_code == 200
    body = r.json()
    assert [i["id"] for i in body["items"]] == [1, 3]  # sắp xếp, bỏ trùng
    assert body["missing_ids"] == [9999]
    first = body["items"][0]
    assert set(first) == {"id", "restaurant_id", "name", "price", "is_available", "restaurant_is_active"}
    assert first["restaurant_id"] == 1 and first["price"] == 55000
    assert first["is_available"] is True and first["restaurant_is_active"] is True


def test_lookup_reports_unavailable_item_and_inactive_restaurant(client):
    client.patch("/menu-items/1/availability", json={"is_available": False}, headers=ADMIN)
    deactivate(client, 2)
    items = {i["id"]: i for i in client.post("/internal/menu-items/lookup", json={"ids": [1, 6]}, headers=INTERNAL).json()["items"]}
    assert items[1]["is_available"] is False and items[1]["restaurant_is_active"] is True
    assert items[6]["restaurant_is_active"] is False  # món 6 thuộc nhà hàng 2


def test_lookup_validation(client):
    for body in ({"ids": []}, {"ids": list(range(1, 52))}, {"ids": ["a"]}, {}):
        assert client.post("/internal/menu-items/lookup", json=body, headers=INTERNAL).status_code == 422
