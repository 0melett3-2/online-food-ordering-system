import os

# Always isolate tests before importing app: never inherit a real DATABASE_URL.
# fresh_db drops tables, so this must NOT use setdefault.
os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"
os.environ["INTERNAL_API_KEY"] = "test-internal-key"
os.environ["SERVICE_NAME"] = "template-test"
os.environ["JWT_SECRET"] = "unit-test-secret-unit-test-secret-1234567890"
os.environ["JWT_EXPIRE_MINUTES"] = "60"
os.environ["BCRYPT_ROUNDS"] = "4"  # băm nhanh cho test
os.environ["SEED_ADMIN_EMAIL"] = "admin@foodapp.local"
os.environ["SEED_ADMIN_PASSWORD"] = "Admin@12345"
os.environ["SEED_CUSTOMER_EMAIL"] = "customer@foodapp.local"
os.environ["SEED_CUSTOMER_PASSWORD"] = "Customer@12345"

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient
from pydantic import BaseModel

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
