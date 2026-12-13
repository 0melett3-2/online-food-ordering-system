import time

import jwt

from app.database import SessionLocal
from app.models import User

SECRET = "unit-test-secret-unit-test-secret-1234567890"


def register(client, email="new.user@example.com", password="Passw0rd!", name="New User", **extra):
    return client.post("/auth/register", json={"email": email, "password": password, "full_name": name, **extra})


def login(client, email, password):
    return client.post("/auth/login", json={"email": email, "password": password})


# ---------- đăng ký ----------
def test_register_creates_customer_without_leaking_password(client):
    r = register(client, email="  Alice@Example.COM ", name="  Alice  ")
    assert r.status_code == 201
    body = r.json()
    assert body["email"] == "alice@example.com"  # chuẩn hóa chữ thường, bỏ khoảng trắng
    assert body["full_name"] == "Alice"
    assert body["role"] == "customer"
    assert "password" not in r.text and "password_hash" not in r.text


def test_register_cannot_choose_role(client):
    r = register(client, email="sneaky@example.com", role="admin")
    assert r.status_code == 201
    assert r.json()["role"] == "customer"


def test_register_duplicate_email_case_insensitive(client):
    assert register(client, email="dup@example.com").status_code == 201
    r = register(client, email="DUP@example.com")
    assert r.status_code == 409
    assert r.json()["code"] == "EMAIL_ALREADY_EXISTS"


def test_register_validation(client):
    assert register(client, email="not-an-email").status_code == 422
    assert register(client, password="short").status_code == 422
    assert register(client, password="x" * 73).status_code == 422
    assert register(client, password="é" * 40).status_code == 422  # 80 byte > 72
    r = register(client, name="   ")
    assert r.status_code == 422
    assert "Passw0rd!" not in r.text


def test_password_is_stored_as_bcrypt_hash(client):
    register(client, email="hash.check@example.com", password="Sup3rSecret!")
    with SessionLocal() as db:
        user = db.query(User).filter_by(email="hash.check@example.com").one()
    assert user.password_hash.startswith("$2")
    assert "Sup3rSecret!" not in user.password_hash


# ---------- đăng nhập ----------
def test_login_returns_valid_jwt(client):
    register(client, email="login.ok@example.com", password="Passw0rd!")
    before = int(time.time())
    r = login(client, "LOGIN.ok@example.com", "Passw0rd!")
    assert r.status_code == 200
    body = r.json()
    assert body["token_type"] == "bearer" and body["expires_in"] == 3600

    claims = jwt.decode(body["access_token"], SECRET, algorithms=["HS256"])
    user_id = client.get("/auth/me", headers={"X-User-Id": claims["sub"], "X-User-Role": "customer"}).json()["id"]
    assert claims["sub"] == str(user_id)  # sub là chuỗi
    assert claims["role"] == "customer"
    assert before + 3590 <= claims["exp"] <= before + 3610


def test_login_failures_are_indistinguishable(client):
    register(client, email="exists@example.com", password="Passw0rd!")
    wrong_pw = login(client, "exists@example.com", "WrongPassw0rd")
    no_user = login(client, "ghost@example.com", "Passw0rd!")
    assert wrong_pw.status_code == no_user.status_code == 401
    assert wrong_pw.json() == no_user.json()
    assert wrong_pw.json()["code"] == "INVALID_CREDENTIALS"


def test_very_long_password_on_login_is_just_rejected(client):
    r = login(client, "exists@example.com", "x" * 100)
    assert r.status_code == 401


def test_seeded_accounts_can_login(client):
    admin = login(client, "admin@foodapp.local", "Admin@12345")
    assert admin.status_code == 200
    assert jwt.decode(admin.json()["access_token"], SECRET, algorithms=["HS256"])["role"] == "admin"
    customer = login(client, "customer@foodapp.local", "Customer@12345")
    assert jwt.decode(customer.json()["access_token"], SECRET, algorithms=["HS256"])["role"] == "customer"


# ---------- /auth/me ----------
def test_me_uses_identity_headers(client):
    r = register(client, email="me@example.com")
    uid = r.json()["id"]
    me = client.get("/auth/me", headers={"X-User-Id": str(uid), "X-User-Role": "customer"})
    assert me.status_code == 200 and me.json()["email"] == "me@example.com"


def test_me_without_identity_or_unknown_user_is_401(client):
    assert client.get("/auth/me").status_code == 401
    r = client.get("/auth/me", headers={"X-User-Id": "999999", "X-User-Role": "customer"})
    assert r.status_code == 401
