"""Tài khoản mẫu: chỉ chèn khi bảng users còn rỗng."""
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import User
from app.security import hash_password

logger = logging.getLogger(__name__)


def table_is_empty(db: Session, model) -> bool:
    return db.execute(select(model.id).limit(1)).first() is None


def run_seed(db: Session) -> None:
    if not table_is_empty(db, User):
        return
    s = get_settings()
    accounts = [
        (s.seed_admin_email, s.seed_admin_password, "Administrator", "admin"),
        (s.seed_customer_email, s.seed_customer_password, "Demo Customer", "customer"),
    ]
    created = 0
    for email, password, full_name, role in accounts:
        if email and password:
            db.add(
                User(
                    email=email.strip().lower(),
                    password_hash=hash_password(password),
                    full_name=full_name,
                    role=role,
                )
            )
            created += 1
    db.commit()
    logger.info("Đã tạo %s tài khoản mẫu", created)
