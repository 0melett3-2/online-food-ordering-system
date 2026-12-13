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

from app.clients.delivery import ShipmentEventInfo, ShipmentInfo, ShippingQuote, get_delivery_client
from app.clients.payment import ExpireResult, PaymentSession, get_payment_client
from app.clients.restaurant import LookupResult, MenuItemInfo, get_restaurant_client
from app.database import Base, SessionLocal, engine
from app.deps import CurrentUser, get_current_user, require_role
from app.errors import ConflictError, ServiceUnavailableError
from app.config import get_settings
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


def _down(target):
    return ServiceUnavailableError(
        f"Service {target} không phản hồi", code="UPSTREAM_UNAVAILABLE",
        details={"target": target, "reason": "connect"},
    )


class FakeRestaurant:
    """Thay Restaurant Service: dữ liệu nằm trong dict, có thể giả lập lỗi."""

    def __init__(self):
        def item(i, rid, name, price, available=True, active=True):
            return MenuItemInfo(id=i, restaurant_id=rid, name=name, price=price,
                                is_available=available, restaurant_is_active=active)
        self.items = {x.id: x for x in [
            item(1, 1, "Pho tai", 55000), item(2, 1, "Quay", 5000),
            item(3, 2, "Com tam", 60000),
            item(4, 1, "Mon het hang", 40000, available=False),
            item(5, 3, "Mon cua quan dong cua", 30000, active=False),
            item(6, 1, "Mon dat", 99_990_000),
        ]}
        self.down = False
        self.calls = []

    def lookup(self, ids):
        self.calls.append(list(ids))
        if self.down:
            raise _down("restaurant")
        found = [self.items[i] for i in sorted(set(ids)) if i in self.items]
        return LookupResult(items=found, missing_ids=[i for i in sorted(set(ids)) if i not in self.items])


class FakeDelivery:
    def __init__(self):
        self.fee, self.km, self.down, self.calls = 20000, 5, False, []
        self.shipments: dict[int, ShipmentInfo] = {}
        self.create_failures = 0   # số lần create_shipment đầu tiên sẽ thất bại
        self.create_calls = 0

    def quote(self, address):
        self.calls.append(address)
        if self.down:
            raise _down("delivery")
        return ShippingQuote(distance_km=self.km, shipping_fee=self.fee)

    def create_shipment(self, order_id, address):
        self.create_calls += 1
        if self.down or self.create_failures > 0:
            self.create_failures = max(0, self.create_failures - 1)
            raise _down("delivery")
        if order_id not in self.shipments:
            self.shipments[order_id] = ShipmentInfo(
                id=len(self.shipments) + 1, order_id=order_id, status="CREATED",
                distance_km=self.km, shipping_fee=self.fee,
                events=[ShipmentEventInfo(status="CREATED", created_at="2026-12-12T10:00:00Z")],
            )
        return self.shipments[order_id]

    def get_shipment(self, order_id):
        if self.down:
            raise _down("delivery")
        return self.shipments.get(order_id)


class FakePayment:
    """Thay Payment Service."""

    def __init__(self):
        self.down = False
        self.paid = False            # giả lập Stripe đã thu tiền (409 khi hủy)
        self.created, self.expired = [], []
        self.sessions = {}

    def create(self, order_id, user_id, amount):
        if self.down:
            raise _down("payment")
        if self.paid:
            raise ConflictError("đã thanh toán", code="PAYMENT_ALREADY_COMPLETED")
        self.created.append((order_id, user_id, amount))
        session = PaymentSession(payment_id=len(self.created), status="PENDING",
                                 checkout_url=f"https://checkout.stripe.com/cs_{order_id}_{len(self.created)}",
                                 expires_at=None)
        self.sessions[order_id] = session
        return session

    def current(self, order_id):
        from app.clients.payment import CurrentPayment
        if self.down:
            raise _down("payment")
        s = self.sessions.get(order_id)
        return CurrentPayment(payment_id=s.payment_id if s else None,
                              status=s.status if s else None)

    def expire(self, order_id):
        if self.down:
            raise _down("payment")
        if self.paid:
            raise ConflictError("đã thanh toán", code="PAYMENT_ALREADY_COMPLETED")
        self.expired.append(order_id)
        return ExpireResult(result="cancelled")


@pytest.fixture(autouse=True)
def fresh_db(client):
    """Mỗi test bắt đầu với DB trống."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


@pytest.fixture(autouse=True)
def fakes():
    restaurant, delivery, payment = FakeRestaurant(), FakeDelivery(), FakePayment()
    app.dependency_overrides[get_restaurant_client] = lambda: restaurant
    app.dependency_overrides[get_delivery_client] = lambda: delivery
    app.dependency_overrides[get_payment_client] = lambda: payment
    # Không chờ thật giữa các lần thử lại shipment.
    get_settings().shipment_retry_delay = 0
    yield restaurant, delivery, payment
    app.dependency_overrides.clear()


@pytest.fixture
def restaurant(fakes):
    return fakes[0]


@pytest.fixture
def delivery(fakes):
    return fakes[1]


@pytest.fixture
def payment(fakes):
    return fakes[2]
