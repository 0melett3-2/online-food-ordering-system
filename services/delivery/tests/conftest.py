import os

# Always isolate tests before importing app: never inherit a real DATABASE_URL.
# fresh_db drops tables, so this must NOT use setdefault.
os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"
os.environ["INTERNAL_API_KEY"] = "test-internal-key"
os.environ["SERVICE_NAME"] = "template-test"

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.clients.order import get_order_client
from app.database import Base, engine
from app.deps import CurrentUser, get_current_user, require_role
from app.main import app


class _Body(BaseModel):
    email: str
    password: str


# Route chỉ dùng trong test để kiểm tra dependency và xử lý lỗi.
@app.get("/_test/whoami")
def _whoami(user: CurrentUser = Depends(get_current_user)):
    return {"id": user.id, "role": user.role}


@app.get("/_test/admin-only")
def _admin_only(user: CurrentUser = Depends(require_role("admin"))):
    return {"ok": True}


@app.post("/_test/login")
def _login(body: _Body):
    return {"ok": True}


@app.get("/_test/boom")
def _boom():
    raise RuntimeError("secret internal detail")


@pytest.fixture(scope="session")
def client():
    # raise_server_exceptions=False để thấy phản hồi 500 thay vì ném lỗi ra test.
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


INTERNAL = {"X-Internal-Key": "test-internal-key"}


ADMIN = {"X-User-Id": "1", "X-User-Role": "admin"}
CUSTOMER = {"X-User-Id": "2", "X-User-Role": "customer"}


class FakeOrder:
    """Thay Order Service: ghi lại các lần báo, có thể giả lập lỗi."""

    def __init__(self):
        self.calls, self.fail = [], False

    def report_delivery(self, order_id, status):
        self.calls.append((order_id, status))
        return not self.fail


@pytest.fixture(autouse=True)
def fresh_db(client):
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


@pytest.fixture(autouse=True)
def order():
    fake = FakeOrder()
    app.dependency_overrides[get_order_client] = lambda: fake
    yield fake
    app.dependency_overrides.clear()
