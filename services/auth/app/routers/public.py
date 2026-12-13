"""Endpoint công khai của Auth (đi qua Gateway)."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import CurrentUser, get_current_user
from app.errors import UnauthorizedError
from app.models import User
from app.schemas import LoginRequest, RegisterRequest, TokenOut, UserOut
from app.security import create_access_token
from app.services import users

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserOut, status_code=201)
def register(body: RegisterRequest, db: Session = Depends(get_db)) -> User:
    """Đăng ký tài khoản khách hàng (role luôn là `customer`)."""
    return users.register_customer(db, body.email, body.password, body.full_name)


@router.post("/login", response_model=TokenOut)
def login(body: LoginRequest, db: Session = Depends(get_db)) -> TokenOut:
    user = users.authenticate(db, body.email, body.password)
    token, expires_in = create_access_token(user.id, user.role)
    return TokenOut(access_token=token, expires_in=expires_in)


@router.get("/me", response_model=UserOut)
def me(current: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)) -> User:
    """Thông tin người đang đăng nhập. Gateway đã xác minh JWT và gắn X-User-Id."""
    user = db.get(User, current.id)
    if user is None:
        raise UnauthorizedError("Tài khoản không còn tồn tại")
    return user
