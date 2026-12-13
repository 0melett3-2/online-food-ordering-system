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
from app.clients.stripe_gateway import (
    CheckoutSession, SessionNotOpen, SignatureError, get_stripe_gateway,
)
from app.database import Base, engine
from app.deps import CurrentUser, get_current_user, require_role
from app.errors import BadGatewayError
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
OTHER = {"X-User-Id": "3", "X-User-Role": "customer"}


class FakeStripe:
    """Thay Stripe: ghi lại lời gọi, có thể giả lập lỗi và trạng thái phiên."""

    def __init__(self):
        from datetime import datetime, timedelta, timezone
        self._now = lambda: datetime.now(timezone.utc)
        self._td = timedelta
        self.sessions: dict[str, CheckoutSession] = {}
        self.created: list[dict] = []
        self.expired: list[str] = []
        self.fail_create = False
        self.timeout_after_create = False
        self.by_key = {}
        self.fail_expire = False
        self.n = 0

    def create_session(self, **kw):
        key = kw["idempotency_key"]
        if key in self.by_key:
            assert self.by_key[key][0] == kw
            return self.by_key[key][1]
        if self.fail_create:
            raise BadGatewayError("Stripe lỗi", code="STRIPE_ERROR")
        self.n += 1
        sid = f"cs_test_{self.n}"
        session = CheckoutSession(
            id=sid, url=f"https://checkout.stripe.com/{sid}",
            expires_at=self._now() + self._td(minutes=30), status="open", payment_status="unpaid",
        )
        self.sessions[sid] = session
        self.created.append(kw)
        self.by_key[key] = (kw.copy(), session)
        if self.timeout_after_create:
            self.timeout_after_create = False
            raise BadGatewayError("Timeout after remote success", code="STRIPE_ERROR")
        return session

    def expire_session(self, session_id):
        if self.fail_expire:
            raise BadGatewayError("Stripe lỗi", code="STRIPE_ERROR")
        session = self.sessions.get(session_id)
        if session is None or session.status != "open":
            raise SessionNotOpen
        session.status = "expired"
        self.expired.append(session_id)

    def retrieve_session(self, session_id):
        return self.sessions[session_id]

    def verify_webhook(self, payload, signature):
        if signature != "valid":
            raise SignatureError

    def pay(self, session_id):
        """Giả lập khách đã trả tiền trên Stripe."""
        s = self.sessions[session_id]
        s.status, s.payment_status = "complete", "paid"


class FakeOrder:
    def __init__(self):
        self.calls, self.fail = [], False

    def report_payment(self, order_id, payment_id, status):
        self.calls.append((order_id, payment_id, status))
        return not self.fail


@pytest.fixture(autouse=True)
def fresh_db(client):
    """Mỗi test bắt đầu với DB trống."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


@pytest.fixture(autouse=True)
def fakes():
    stripe, order = FakeStripe(), FakeOrder()
    app.dependency_overrides[get_stripe_gateway] = lambda: stripe
    app.dependency_overrides[get_order_client] = lambda: order
    yield stripe, order
    app.dependency_overrides.clear()


@pytest.fixture
def stripe(fakes):
    return fakes[0]


@pytest.fixture
def order(fakes):
    return fakes[1]
