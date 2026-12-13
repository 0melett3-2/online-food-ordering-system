"""Endpoint chỉ dành cho gọi giữa các service (Gateway chặn /internal/*)."""
from fastapi import APIRouter, Depends

from app.config import get_settings
from app.deps import verify_internal_key

router = APIRouter(
    prefix="/internal",
    tags=["internal"],
    dependencies=[Depends(verify_internal_key)],
)


@router.get("/ping")
def ping() -> dict:
    return {"pong": True, "service": get_settings().service_name}
