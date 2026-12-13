"""Kết nối PostgreSQL bằng SQLAlchemy đồng bộ."""
import logging
import time
from collections.abc import Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class Base(DeclarativeBase):
    pass


def _build_engine():
    url = settings.database_url
    if url.startswith("sqlite"):
        # Chỉ dùng cho test: SQLite trong bộ nhớ, dùng chung một kết nối.
        return create_engine(
            url, connect_args={"check_same_thread": False}, poolclass=StaticPool
        )
    return create_engine(url, pool_pre_ping=True)


engine = _build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_db() -> bool:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


def wait_for_db() -> None:
    """Thử kết nối lại nhiều lần để chờ container Postgres sẵn sàng."""
    attempts = settings.db_connect_retries
    for attempt in range(1, attempts + 1):
        if check_db():
            logger.info("Database sẵn sàng")
            return
        logger.warning("Chưa kết nối được database (lần %s/%s)", attempt, attempts)
        time.sleep(settings.db_connect_retry_delay)
    raise RuntimeError("Không kết nối được database sau nhiều lần thử")
