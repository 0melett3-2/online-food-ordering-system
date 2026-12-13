"""Client thật (RestaurantClient, DeliveryClient) với server giả bằng MockTransport."""
import json

import httpx
import pytest

from app.clients.base import ServiceClient
from app.clients.delivery import DeliveryClient
from app.clients.restaurant import RestaurantClient
from app.errors import BadGatewayError, ServiceUnavailableError


def make(cls, target, handler):
    return cls(ServiceClient(target, "http://x", transport=httpx.MockTransport(handler), backoff_seconds=0))


def test_restaurant_lookup_sends_ids_and_parses_response():
    seen = {}

    def handler(request):
        seen["path"], seen["body"] = request.url.path, json.loads(request.content)
        return httpx.Response(200, json={
            "items": [{"id": 1, "restaurant_id": 1, "name": "Pho", "price": 55000, "is_available": True, "restaurant_is_active": True}],
            "missing_ids": [9],
        })

    result = make(RestaurantClient, "restaurant", handler).lookup([1, 9])
    assert seen == {"path": "/internal/menu-items/lookup", "body": {"ids": [1, 9]}}
    assert result.items[0].price == 55000 and result.missing_ids == [9]


def test_restaurant_lookup_retries_after_a_dead_connection():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        if calls["n"] == 1:
            raise httpx.ConnectError("stale connection")
        return httpx.Response(200, json={"items": [], "missing_ids": [1]})

    assert make(RestaurantClient, "restaurant", handler).lookup([1]).missing_ids == [1]
    assert calls["n"] == 2


@pytest.mark.parametrize("response", [httpx.Response(403, json={}), httpx.Response(200, json={"items": "x"}), httpx.Response(500)])
def test_restaurant_bad_replies_become_502(response):
    with pytest.raises(BadGatewayError):
        make(RestaurantClient, "restaurant", lambda r: response).lookup([1])


def test_delivery_quote():
    client = make(DeliveryClient, "delivery", lambda r: httpx.Response(200, json={"distance_km": 7, "shipping_fee": 28000}))
    q = client.quote("19 Nguyen Huu Tho")
    assert (q.distance_km, q.shipping_fee) == (7, 28000)


def test_delivery_unreachable_becomes_503():
    def handler(request):
        raise httpx.ConnectError("down")

    with pytest.raises(ServiceUnavailableError) as exc:
        make(DeliveryClient, "delivery", handler).quote("19 Nguyen Huu Tho")
    assert exc.value.details["target"] == "delivery"


# ---------- Payment và Delivery (giai đoạn 5, 6) ----------
from app.clients.payment import PaymentClient
from app.errors import ConflictError

SESSION = {"payment_id": 5, "status": "PENDING", "checkout_url": "https://checkout.stripe.com/x", "expires_at": None}
SHIPMENT = {"id": 4, "order_id": 12, "status": "CREATED", "distance_km": 5, "shipping_fee": 20000,
            "events": [{"status": "CREATED", "note": None, "created_at": "2026-12-12T10:00:00Z"}]}


@pytest.mark.parametrize("status", [200, 201])
def test_payment_create_accepts_new_and_existing_session(status):
    seen = {}

    def handler(request):
        seen["path"], seen["body"] = request.url.path, json.loads(request.content)
        return httpx.Response(status, json=SESSION)

    s = make(PaymentClient, "payment", handler).create(12, 2, 135000)
    assert seen == {"path": "/internal/payments", "body": {"order_id": 12, "user_id": 2, "amount": 135000}}
    assert s.payment_id == 5 and s.checkout_url.endswith("/x")


def test_payment_conflict_and_errors_are_mapped():
    client = make(PaymentClient, "payment", lambda r: httpx.Response(409, json={"code": "PAYMENT_ALREADY_COMPLETED"}))
    with pytest.raises(ConflictError) as exc:
        client.create(12, 2, 1000)
    assert exc.value.code == "PAYMENT_ALREADY_COMPLETED"
    with pytest.raises(ConflictError):
        client.expire(12)
    with pytest.raises(BadGatewayError):
        make(PaymentClient, "payment", lambda r: httpx.Response(502, json={})).create(12, 2, 1000)
    with pytest.raises(BadGatewayError):  # 422 từ Payment cũng là lỗi phía dưới
        make(PaymentClient, "payment", lambda r: httpx.Response(422, json={})).create(12, 2, 1000)


def test_payment_create_is_not_retried_automatically():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        raise httpx.ConnectError("down")

    with pytest.raises(ServiceUnavailableError):
        make(PaymentClient, "payment", handler).create(12, 2, 1000)
    assert calls["n"] == 1


def test_payment_expire_parses_result():
    c = make(PaymentClient, "payment", lambda r: httpx.Response(200, json={"result": "cancelled"}))
    assert c.expire(12).result == "cancelled"


def test_delivery_create_and_get_shipment():
    def handler(request):
        if request.method == "POST":
            assert json.loads(request.content) == {"order_id": 12, "address": "19 Nguyen Huu Tho"}
            return httpx.Response(201, json=SHIPMENT)
        return httpx.Response(200, json=SHIPMENT)

    c = make(DeliveryClient, "delivery", handler)
    assert c.create_shipment(12, "19 Nguyen Huu Tho").status == "CREATED"
    assert c.get_shipment(12).events[0].status == "CREATED"


def test_delivery_get_shipment_404_is_none_and_5xx_raises():
    assert make(DeliveryClient, "delivery", lambda r: httpx.Response(404, json={})).get_shipment(12) is None
    with pytest.raises(BadGatewayError):
        make(DeliveryClient, "delivery", lambda r: httpx.Response(500, json={})).get_shipment(12)
