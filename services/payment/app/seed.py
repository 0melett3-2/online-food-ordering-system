"""Dữ liệu mẫu: chỉ chèn khi bảng còn rỗng để chạy lại không nhân đôi."""
from sqlalchemy import select
from sqlalchemy.orm import Session


def table_is_empty(db: Session, model) -> bool:
    return db.execute(select(model.id).limit(1)).first() is None


def run_seed(db: Session) -> None:
    """Template không có dữ liệu mẫu. Mỗi service ghi đè hàm này."""
    return None
