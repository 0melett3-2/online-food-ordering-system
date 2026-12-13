import httpx
import pytest

from app.errors import BadGatewayError, ServiceUnavailableError
from pydantic import BaseModel

from app.clients.base import ServiceClient, parse_response
from tests.conftest import INTERNAL


# ---------- hệ thống ----------
def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "service": "template-test"}


def test_ready_checks_database(client):
    assert client.get("/ready").json()["status"] == "ready"


def test_request_id_is_generated_and_echoed(client):
    assert client.get("/health").headers["x-request-id"]
    r = client.get("/health", headers={"X-Request-ID": "abc123"})
    assert r.headers["x-request-id"] == "abc123"


# ---------- định dạng lỗi ----------
def test_unknown_path_uses_error_format(client):
    r = client.get("/does-not-exist")
    assert r.status_code == 404
    assert r.json() == {"code": "NOT_FOUND", "message": "Not Found", "details": None}


def test_method_not_allowed_uses_error_format(client):
    r = client.post("/health")
    assert r.status_code == 405
    assert r.json()["code"] == "METHOD_NOT_ALLOWED"


def test_validation_error_format_and_no_input_echo(client):
    r = client.post("/_test/login", json={"email": "a@b.c", "password": 12345})
    assert r.status_code == 422
    body = r.json()
    assert body["code"] == "VALIDATION_ERROR"
    assert body["details"][0]["loc"] == ["body", "password"]
    assert "12345" not in r.text  # không phản hồi lại dữ liệu người dùng gửi


def test_unexpected_error_is_hidden(client):
    r = client.get("/_test/boom")
    assert r.status_code == 500
    assert r.json()["code"] == "INTERNAL_ERROR"
    assert "secret internal detail" not in r.text


# ---------- dependency ----------
def test_internal_requires_key(client):
    assert client.get("/internal/ping").status_code == 403
    assert client.get("/internal/ping", headers={"X-Internal-Key": "wrong"}).status_code == 403
    r = client.get("/internal/ping", headers=INTERNAL)
    assert r.status_code == 200 and r.json()["pong"] is True


def test_current_user_headers(client):
    assert client.get("/_test/whoami").status_code == 401
    assert client.get("/_test/whoami", headers={"X-User-Id": "x", "X-User-Role": "customer"}).status_code == 401
    assert client.get("/_test/whoami", headers={"X-User-Id": "1", "X-User-Role": "hacker"}).status_code == 401
    r = client.get("/_test/whoami", headers={"X-User-Id": "7", "X-User-Role": "customer"})
    assert r.json() == {"id": 7, "role": "customer"}


def test_require_role(client):
    customer = {"X-User-Id": "1", "X-User-Role": "customer"}
    admin = {"X-User-Id": "2", "X-User-Role": "admin"}
    assert client.get("/_test/admin-only", headers=customer).status_code == 403
    assert client.get("/_test/admin-only", headers=admin).status_code == 200


# ---------- metrics ----------
def test_metrics_exposed(client):
    client.get("/does-not-exist")
    client.get("/_test/boom")
    text = client.get("/metrics").text
    assert "http_requests_total" in text
    assert "http_request_duration_seconds" in text
    assert "inter_service_call_errors_total" in text
    assert 'status="500"' in text  # mã chính xác, không gộp thành 5xx
    assert 'handler="/health"' not in text  # health bị loại khỏi metrics


# ---------- client gọi service khác ----------
def _client(handler, **kw):
    return ServiceClient("restaurant", "http://restaurant", transport=httpx.MockTransport(handler), backoff_seconds=0, **kw)


def test_client_sends_internal_key_and_returns_4xx():
    seen = {}

    def handler(request):
        seen["key"] = request.headers["x-internal-key"]
        return httpx.Response(404, json={"code": "NOT_FOUND"})

    r = _client(handler).request("GET", "/x")
    assert r.status_code == 404
    assert seen["key"] == "test-internal-key"


def test_client_retries_get_on_5xx_then_succeeds():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        return httpx.Response(503) if calls["n"] < 3 else httpx.Response(200, json={"ok": True})

    assert _client(handler).request("GET", "/x").json() == {"ok": True}
    assert calls["n"] == 3


def test_client_does_not_retry_post_by_default():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        return httpx.Response(500)

    with pytest.raises(BadGatewayError):
        _client(handler).request("POST", "/x", json={})
    assert calls["n"] == 1


def test_client_connect_error_becomes_503_and_counts_metric(client):
    def handler(request):
        raise httpx.ConnectError("down")

    with pytest.raises(ServiceUnavailableError) as exc:
        _client(handler).request("GET", "/x")
    assert exc.value.details == {"target": "restaurant", "reason": "connect"}
    assert 'inter_service_call_errors_total{reason="connect",target="restaurant"}' in client.get("/metrics").text


def test_client_timeout_becomes_503():
    def handler(request):
        raise httpx.ReadTimeout("slow")

    with pytest.raises(ServiceUnavailableError) as exc:
        _client(handler).request("POST", "/x", json={})
    assert exc.value.details["reason"] == "timeout"


# ---------- parse_response ----------
class _Pong(BaseModel):
    pong: bool


def test_parse_response_valid():
    r = httpx.Response(200, json={"pong": True})
    assert parse_response(r, _Pong, "x").pong is True


def test_parse_response_wrong_status_is_502():
    with pytest.raises(BadGatewayError) as exc:
        parse_response(httpx.Response(403, json={}), _Pong, "restaurant")
    assert exc.value.code == "UPSTREAM_ERROR" and exc.value.details["status"] == 403


@pytest.mark.parametrize("payload", [{"unexpected": 1}, {"pong": "not-a-bool"}, "not json"])
def test_parse_response_bad_body_is_502(payload):
    r = httpx.Response(200, content=payload.encode() if isinstance(payload, str) else __import__("json").dumps(payload).encode())
    with pytest.raises(BadGatewayError) as exc:
        parse_response(r, _Pong, "delivery")
    assert exc.value.code == "UPSTREAM_BAD_RESPONSE"
