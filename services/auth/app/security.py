"""Băm mật khẩu (bcrypt) và cấp JWT (HS256)."""
from datetime import datetime, timedelta, timezone
from functools import lru_cache

import bcrypt
import jwt

from app.config import get_settings


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt(rounds=get_settings().bcrypt_rounds)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("ascii")


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("ascii"))
    except ValueError:  # ví dụ mật khẩu dài hơn 72 byte
        return False


@lru_cache
def dummy_hash() -> str:
    """Hash giả để đăng nhập với email không tồn tại cũng tốn thời gian như email có tồn tại."""
    return hash_password("dummy-password-for-timing")


def create_access_token(user_id: int, role: str) -> tuple[str, int]:
    """Trả về (token, số giây hiệu lực). `sub` phải là chuỗi theo chuẩn JWT."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    lifetime = timedelta(minutes=settings.jwt_expire_minutes)
    payload = {
        "sub": str(user_id),
        "role": role,
        "iat": now,
        "exp": now + lifetime,
    }
    token = jwt.encode(payload, settings.jwt_secret, algorithm="HS256")
    return token, int(lifetime.total_seconds())
