from fastapi import APIRouter

from app.config import get_settings
from app.database import check_db
from app.errors import ServiceUnavailableError

router = APIRouter(tags=["system"])


@router.get("/health")
def health() -> dict:
    """Liveness: tiến trình còn sống. Dùng cho healthcheck của Docker."""
    return {"status": "ok", "service": get_settings().service_name}


@router.get("/ready")
def ready() -> dict:
    """Readiness: kiểm tra thêm kết nối database."""
    if not check_db():
        raise ServiceUnavailableError("Database chưa sẵn sàng", code="DB_UNAVAILABLE")
    return {"status": "ready", "service": get_settings().service_name}
