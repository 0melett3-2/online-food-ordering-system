"""Xác minh JWT do Auth cấp."""
from dataclasses import dataclass

import jwt

VALID_ROLES = {"customer", "admin"}


@dataclass(frozen=True)
class Identity:
    user_id: str
    role: str


class TokenError(Exception):
    """reason: 'invalid' hoặc 'expired'."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def parse_authorization(value: str | None) -> str | None:
    """Trả về token, None nếu không có header; ném TokenError nếu header sai định dạng."""
    if value is None or not value.strip():
        return None
    parts = value.strip().split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise TokenError("invalid")
    return parts[1]


def decode_token(token: str, secret: str) -> Identity:
    try:
        claims = jwt.decode(
            token,
            secret,
            algorithms=["HS256"],  # chỉ HS256: chặn "alg: none" và đổi thuật toán
            options={"require": ["exp", "sub", "role"]},
        )
    except jwt.ExpiredSignatureError:
        raise TokenError("expired") from None
    except jwt.InvalidTokenError:
        raise TokenError("invalid") from None

    sub, role = claims["sub"], claims["role"]
    if not isinstance(sub, str) or not sub.isdigit() or role not in VALID_ROLES:
        raise TokenError("invalid")
    return Identity(user_id=sub, role=role)
