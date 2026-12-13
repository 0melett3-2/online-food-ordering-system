"""Hành vi chuyển tiếp của Gateway (đã đăng nhập hoặc route công khai)."""
import httpx
import pytest

from tests.conftest import auth, state


@pytest.mark.parametrize(
    "method, path, host, headers",
    [
        ("POST", "/auth/login", "auth-service", {}),
        ("GET", "/restaurants/1/menu", "restaurant-service", {}),
        ("PUT", "/menu-items/3", "restaurant-service", auth("admin")),
        ("GET", "/orders", "order-service", auth()),
        ("GET", "/payments/order/9", "payment-service", auth()),
        ("GET", "/shipments", "delivery-service", auth("admin")),
    ],
)
def test_routes_to_correct_service(client, method, path, host, headers):
    assert client.request(method, path, headers=headers).status_code == 200
    sent = state["calls"][0]
    assert sent.url.host == host and sent.url.port == 8000
    assert sent.url.path == path


def test_query_method_and_body_are_forwarded(client):
    state["handler"] = lambda r: httpx.Response(201, json={"id": 1})
    r = client.post("/orders?x=1&y=a%20b", json={"items": []}, headers=auth())
    assert r.status_code == 201 and r.json() == {"id": 1}
    sent = state["calls"][0]
    assert sent.method == "POST"
    assert sent.url.query == b"x=1&y=a%20b"
    assert sent.read() == b'{"items":[]}'


def test_raw_body_and_stripe_signature_are_untouched(client):
    raw = b'{"a": 1,  "b":2}\n'
    client.post(
        "/payments/webhook/stripe",
        content=raw,
        headers={"Stripe-Signature": "t=1,v1=abc", "Content-Type": "application/json"},
    )
    sent = state["calls"][0]
    assert sent.read() == raw
    assert sent.headers["stripe-signature"] == "t=1,v1=abc"


def test_identity_comes_only_from_the_token(client):
    client.get(
        "/orders",
        headers={**auth("customer", sub="42"), "X-User-Id": "1", "X-User-Role": "admin", "X-Internal-Key": "guess"},
    )
    sent = state["calls"][0]
    assert sent.headers["x-user-id"] == "42"
    assert sent.headers["x-user-role"] == "customer"
    assert "x-internal-key" not in sent.headers


def test_forged_identity_headers_are_dropped_on_public_routes(client):
    client.get("/restaurants", headers={"X-User-Id": "1", "X-User-Role": "admin"})
    sent = state["calls"][0]
    assert "x-user-id" not in sent.headers and "x-user-role" not in sent.headers


def test_authorization_header_is_not_forwarded(client):
    client.get("/orders", headers=auth())
    assert "authorization" not in state["calls"][0].headers


def test_hop_by_hop_and_host_not_forwarded(client):
    client.get("/orders", headers={**auth(), "Upgrade": "websocket", "Proxy-Authorization": "x", "TE": "trailers"})
    sent = state["calls"][0]
    assert "upgrade" not in sent.headers
    assert "proxy-authorization" not in sent.headers
    assert "te" not in sent.headers
    assert sent.headers["host"] == "order-service:8000"


@pytest.mark.parametrize(
    "path",
    [
        "/internal/ping",
        "/internal/menu-items/lookup",
        "/auth/../internal/ping",
        "/auth/%2e%2e/internal/ping",
        "/auth%2F..%2Finternal/ping",
        "/unknown",
        "/",
    ],
)
def test_internal_and_unknown_paths_never_reach_services(client, path):
    r = client.get(path, headers=auth("admin"))  # kể cả admin cũng không vào được
    assert r.status_code == 404
    assert r.json()["code"] == "NOT_FOUND"
    assert state["calls"] == []


def test_upstream_responses_pass_through_unchanged(client):
    state["handler"] = lambda r: httpx.Response(
        409, json={"code": "CONFLICT", "message": "m", "details": None}, headers={"X-Custom": "v"}
    )
    r = client.get("/orders/1", headers=auth())
    assert r.status_code == 409 and r.json()["code"] == "CONFLICT"
    assert r.headers["x-custom"] == "v"

    state["handler"] = lambda r: httpx.Response(500, json={"code": "INTERNAL_ERROR"})
    assert client.get("/orders/1", headers=auth()).status_code == 500  # không bị đổi thành 503


def test_upstream_down_returns_503(client):
    def boom(request):
        raise httpx.ConnectError("down")

    state["handler"] = boom
    r = client.get("/payments/order/1", headers=auth())
    assert r.status_code == 503
    body = r.json()
    assert body["code"] == "UPSTREAM_UNAVAILABLE"
    assert body["details"] == {"service": "payment", "reason": "connect"}


def test_upstream_timeout_returns_503(client):
    def slow(request):
        raise httpx.ReadTimeout("slow")

    state["handler"] = slow
    r = client.get("/orders", headers=auth())
    assert r.status_code == 503 and r.json()["details"]["reason"] == "timeout"


def test_request_id_is_forwarded_and_echoed(client):
    r = client.get("/orders", headers={**auth(), "X-Request-ID": "rid-123"})
    assert r.headers["x-request-id"] == "rid-123"
    assert state["calls"][0].headers["x-request-id"] == "rid-123"

    r = client.get("/orders", headers=auth())
    generated = r.headers["x-request-id"]
    assert generated and state["calls"][1].headers["x-request-id"] == generated


def test_health(client):
    assert client.get("/health").json() == {"status": "ok", "service": "gateway"}


def test_ready_all_up_and_degraded(client):
    r = client.get("/ready")
    assert r.status_code == 200
    assert r.json()["services"] == {
        "auth": "up", "restaurant": "up", "order": "up", "payment": "up", "delivery": "up",
    }

    def one_down(request):
        if request.url.host == "order-service":
            raise httpx.ConnectError("down")
        return httpx.Response(200, json={"status": "ok"})

    state["handler"] = one_down
    r = client.get("/ready")
    assert r.status_code == 503
    assert r.json()["details"]["services"]["order"] == "down"


def test_metrics_requires_dedicated_token_and_blocks_proxy(client):
    client.get("/orders", headers=auth())
    ok = client.get("/metrics", headers={"Authorization": "Bearer test-metrics-token"})
    assert client.get("/metrics").status_code == 404
    assert client.get("/metrics", headers={"Authorization": "Bearer wrong"}).status_code == 404
    assert ok.status_code == 200
    assert 'gateway_upstream_requests_total{service="order",status="200"}' in ok.text
    assert client.get("/metrics", headers={"X-Forwarded-For": "1.2.3.4", "Authorization": "Bearer test-metrics-token"}).status_code == 404
