import os

# Phải đặt trước khi import app.
os.environ["METRICS_TOKEN"] = "test-metrics-token"
os.environ["JWT_SECRET"] = "unit-test-secret-unit-test-secret-1234567890"

import time

import httpx
import jwt
import pytest
from fastapi.testclient import TestClient

from app.main import create_app

SECRET = os.environ["JWT_SECRET"]

# Một app cho cả phiên test (Instrumentator đăng ký metric toàn cục nên không tạo lại nhiều lần).
state = {"handler": None, "calls": []}


def _transport_handler(request: httpx.Request) -> httpx.Response:
    state["calls"].append(request)
    return state["handler"](request)


def make_token(sub="7", role="customer", *, secret=SECRET, exp_in=3600, algorithm="HS256", **overrides):
    now = int(time.time())
    claims = {"sub": sub, "role": role, "iat": now, "exp": now + exp_in}
    claims.update(overrides)
    claims = {k: v for k, v in claims.items() if v is not None}
    return jwt.encode(claims, secret, algorithm=algorithm)


def auth(role="customer", sub="7", **kw):
    return {"Authorization": f"Bearer {make_token(sub, role, **kw)}"}


@pytest.fixture(scope="session")
def client():
    app = create_app(transport=httpx.MockTransport(_transport_handler))
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


@pytest.fixture(autouse=True)
def reset():
    state["calls"].clear()
    state["handler"] = lambda request: httpx.Response(200, json={"ok": True})
