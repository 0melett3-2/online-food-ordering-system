"""Logic nghiệp vụ người dùng, không phụ thuộc FastAPI."""
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import ConflictError, UnauthorizedError
from app.models import User
from app.security import dummy_hash, hash_password, verify_password


def get_by_email(db: Session, email: str) -> User | None:
    return db.execute(select(User).where(User.email == email)).scalar_one_or_none()


def register_customer(db: Session, email: str, password: str, full_name: str) -> User:
    """Luôn tạo role `customer`; không có đường nào tạo admin qua API."""
    if get_by_email(db, email):
        raise ConflictError("Email đã được đăng ký", code="EMAIL_ALREADY_EXISTS")
    user = User(
        email=email,
        password_hash=hash_password(password),
        full_name=full_name,
        role="customer",
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:  # hai yêu cầu đăng ký cùng email chạy đua
        db.rollback()
        raise ConflictError("Email đã được đăng ký", code="EMAIL_ALREADY_EXISTS") from None
    db.refresh(user)
    return user


def authenticate(db: Session, email: str, password: str) -> User:
    user = get_by_email(db, email)
    # Luôn băm một lần, kể cả khi email không tồn tại, để không lộ email nào đã đăng ký qua thời gian phản hồi.
    password_ok = verify_password(password, user.password_hash if user else dummy_hash())
    if user is None or not password_ok:
        raise UnauthorizedError("Email hoặc mật khẩu không đúng", code="INVALID_CREDENTIALS")
    return user
