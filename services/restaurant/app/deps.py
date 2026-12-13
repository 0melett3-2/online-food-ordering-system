"""Dependency dùng chung: danh tính từ Gateway và khóa gọi nội bộ."""
import secrets
from dataclasses import dataclass

from fastapi import Depends, Header

from app.config import get_settings
from app.errors import ForbiddenError, UnauthorizedError

VALID_ROLES = {"customer", "admin"}


@dataclass(frozen=True)
class CurrentUser:
    id: int
    role: str

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"


def get_current_user(
    x_user_id: str | None = Header(default=None),
    x_user_role: str | None = Header(default=None),
) -> CurrentUser:
    """Gateway đã xác minh JWT và gắn X-User-Id, X-User-Role."""
    if not x_user_id or not x_user_role:
        raise UnauthorizedError("Thiếu thông tin người dùng")
    try:
        user_id = int(x_user_id)
    except ValueError:
        raise UnauthorizedError("X-User-Id không hợp lệ") from None
    if x_user_role not in VALID_ROLES:
        raise UnauthorizedError("X-User-Role không hợp lệ")
    return CurrentUser(id=user_id, role=x_user_role)


def get_optional_user(
    x_user_id: str | None = Header(default=None),
    x_user_role: str | None = Header(default=None),
) -> CurrentUser | None:
    """Dùng cho endpoint công khai: có danh tính nếu Gateway đã xác minh token, ngược lại None."""
    try:
        return get_current_user(x_user_id, x_user_role)
    except UnauthorizedError:
        return None


def require_role(*roles: str):
    def checker(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.role not in roles:
            raise ForbiddenError("Không đủ quyền thực hiện thao tác này")
        return user

    return checker


def verify_internal_key(x_internal_key: str | None = Header(default=None)) -> None:
    expected = get_settings().internal_api_key.encode()
    given = (x_internal_key or "").encode()
    if not secrets.compare_digest(given, expected):
        raise ForbiddenError("Khóa nội bộ không hợp lệ")
