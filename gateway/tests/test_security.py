"""Xác thực JWT và phân quyền tại Gateway."""
import jwt
import pytest

from app.rules import Access, match_rule
from tests.conftest import SECRET, auth, make_token, state


# ---------- bảng quyền ----------
@pytest.mark.parametrize(
    "method, path, expected",
    [
        ("POST", "/auth/register", Access.PUBLIC),
        ("POST", "/auth/login", Access.PUBLIC),
        ("GET", "/auth/me", Access.AUTHENTICATED),
        ("GET", "/restaurants", Access.PUBLIC),
        ("GET", "/restaurants/12", Access.PUBLIC),
        ("GET", "/restaurants/12/menu", Access.PUBLIC),
        ("POST", "/restaurants", Access.ADMIN),
        ("PUT", "/restaurants/12", Access.ADMIN),
        ("POST", "/restaurants/12/menu-items", Access.ADMIN),
        ("PUT", "/menu-items/5", Access.ADMIN),
        ("PATCH", "/menu-items/5/availability", Access.ADMIN),
        ("POST", "/orders", Access.AUTHENTICATED),
        ("GET", "/orders", Access.AUTHENTICATED),
        ("GET", "/orders/3", Access.AUTHENTICATED),
        ("POST", "/orders/3/cancel", Access.AUTHENTICATED),
        ("POST", "/orders/3/pay", Access.AUTHENTICATED),
        ("GET", "/orders/3/tracking", Access.AUTHENTICATED),
        ("GET", "/payments/order/3", Access.AUTHENTICATED),
        ("POST", "/payments/webhook/stripe", Access.PUBLIC),
        ("GET", "/payments/return", Access.PUBLIC),
        ("GET", "/shipments", Access.ADMIN),
        ("PATCH", "/shipments/4/status", Access.ADMIN),
    ],
)
def test_rule_table(method, path, expected):
    assert match_rule(method, path).access is expected


@pytest.mark.parametrize(
    "method, path",
    [
        ("DELETE", "/orders/3"),            # method không có trong danh sách trắng
        ("PUT", "/orders/3"),
        ("GET", "/payments/webhook/stripe"),
        ("POST", "/payments/return"),
        ("GET", "/restaurants/abc"),        # ID không phải số
        ("GET", "/orders/3/"),              # có dấu / thừa
        ("GET", "/orders/3/secret"),
        ("POST", "/shipments"),
        ("GET", "/internal/ping"),
        ("OPTIONS", "/orders"),
    ],
)
def test_unlisted_routes_are_404_even_for_admin(client, method, path):
    r = client.request(method, path, headers=auth("admin"))
    assert r.status_code == 404
    assert state["calls"] == []


# ---------- thiếu / sai token ----------
@pytest.mark.parametrize("method, path", [("GET", "/orders"), ("GET", "/auth/me"), ("GET", "/shipments"), ("POST", "/orders")])
def test_missing_token_is_401(client, method, path):
    r = client.request(method, path)
    assert r.status_code == 401
    assert r.json()["code"] == "UNAUTHORIZED"
    assert r.headers["www-authenticate"] == "Bearer"
    assert state["calls"] == []


@pytest.mark.parametrize("header", ["Token abc", "Bearer", "Bearer a b", "abc", "Basic dXNlcjpwdw=="])
def test_malformed_authorization_header_is_401(client, header):
    r = client.get("/orders", headers={"Authorization": header})
    assert r.status_code == 401 and r.json()["code"] == "INVALID_TOKEN"
    assert state["calls"] == []


def test_garbage_token_is_401(client):
    r = client.get("/orders", headers={"Authorization": "Bearer not.a.jwt"})
    assert r.status_code == 401 and r.json()["code"] == "INVALID_TOKEN"


def test_wrong_signature_is_401(client):
    r = client.get("/orders", headers=auth(secret="another-secret-another-secret-another-1234"))
    assert r.status_code == 401 and r.json()["code"] == "INVALID_TOKEN"
    assert state["calls"] == []


def test_expired_token_is_401(client):
    r = client.get("/orders", headers=auth(exp_in=-10))
    assert r.status_code == 401
    assert r.json()["code"] == "TOKEN_EXPIRED"
    assert state["calls"] == []


def test_alg_none_token_is_rejected(client):
    token = jwt.encode({"sub": "1", "role": "admin", "exp": 4102444800}, key=None, algorithm="none")
    r = client.get("/shipments", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401
    assert state["calls"] == []


def test_other_hmac_algorithm_is_rejected(client):
    r = client.get("/orders", headers=auth(algorithm="HS512"))
    assert r.status_code == 401


@pytest.mark.parametrize(
    "overrides",
    [
        {"role": None},          # thiếu role
        {"sub": None},           # thiếu sub
        {"role": "superuser"},   # role không hợp lệ
        {"sub": "abc"},          # sub không phải số
        {"exp": None},           # thiếu exp (token vĩnh viễn)
    ],
)
def test_token_with_bad_or_missing_claims_is_401(client, overrides):
    import time
    claims = {"sub": "7", "role": "customer", "exp": int(time.time()) + 3600}
    claims.update(overrides)
    claims = {k: v for k, v in claims.items() if v is not None}
    token = jwt.encode(claims, SECRET, algorithm="HS256")
    r = client.get("/orders", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401 and state["calls"] == []


# ---------- phân quyền ----------
@pytest.mark.parametrize(
    "method, path",
    [("POST", "/restaurants"), ("PUT", "/menu-items/1"), ("PATCH", "/menu-items/1/availability"), ("GET", "/shipments"), ("PATCH", "/shipments/1/status")],
)
def test_customer_cannot_use_admin_routes(client, method, path):
    r = client.request(method, path, headers=auth("customer"))
    assert r.status_code == 403
    assert r.json()["code"] == "FORBIDDEN"
    assert state["calls"] == []


@pytest.mark.parametrize(
    "method, path",
    [("POST", "/restaurants"), ("PUT", "/menu-items/1"), ("GET", "/shipments")],
)
def test_admin_can_use_admin_routes(client, method, path):
    assert client.request(method, path, headers=auth("admin", sub="1")).status_code == 200
    assert state["calls"][0].headers["x-user-role"] == "admin"


def test_both_roles_can_use_authenticated_routes(client):
    assert client.get("/orders", headers=auth("customer")).status_code == 200
    assert client.get("/orders", headers=auth("admin")).status_code == 200


# ---------- route công khai ----------
def test_public_routes_work_without_token(client):
    assert client.get("/restaurants").status_code == 200
    assert client.post("/auth/login", json={"email": "a@b.c", "password": "x"}).status_code == 200
    assert client.post("/payments/webhook/stripe", content=b"{}").status_code == 200


def test_public_route_attaches_identity_when_token_is_valid(client):
    client.get("/restaurants", headers=auth("admin", sub="1"))
    sent = state["calls"][0]
    assert sent.headers["x-user-id"] == "1" and sent.headers["x-user-role"] == "admin"


def test_public_route_treats_bad_token_as_anonymous(client):
    r = client.get("/restaurants", headers={"Authorization": "Bearer garbage"})
    assert r.status_code == 200
    assert "x-user-id" not in state["calls"][0].headers
    r = client.get("/restaurants", headers=auth(exp_in=-10))
    assert r.status_code == 200
    assert "x-user-role" not in state["calls"][1].headers


# ---------- metrics ----------
def test_auth_failures_are_counted(client):
    client.get("/orders")
    client.get("/orders", headers=auth(exp_in=-10))
    client.get("/shipments", headers=auth("customer"))
    client.get("/orders", headers={"Authorization": "Bearer garbage"})
    text = client.get("/metrics", headers={"Authorization": "Bearer test-metrics-token"}).text
    for reason in ("missing", "expired", "forbidden", "invalid"):
        assert f'gateway_auth_failures_total{{reason="{reason}"}}' in text
