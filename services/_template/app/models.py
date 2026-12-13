"""Khai báo các bảng của service tại đây.

Mọi model phải import Base từ app.database để create_all() nhìn thấy.
Ví dụ:

    from sqlalchemy import String
    from sqlalchemy.orm import Mapped, mapped_column

    class Example(Base):
        __tablename__ = "examples"
        id: Mapped[int] = mapped_column(primary_key=True)
        name: Mapped[str] = mapped_column(String(100))
"""
from app.database import Base  # noqa: F401
