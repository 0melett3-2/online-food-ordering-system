"""Endpoint chỉ dành cho gọi giữa các service (Gateway chặn /internal/*)."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.deps import verify_internal_key
from app.schemas import LookupItem, LookupRequest, LookupResponse
from app.services import catalog

router = APIRouter(
    prefix="/internal",
    tags=["internal"],
    dependencies=[Depends(verify_internal_key)],
)


@router.get("/ping")
def ping() -> dict:
    return {"pong": True, "service": get_settings().service_name}


@router.post("/menu-items/lookup", response_model=LookupResponse)
def lookup_menu_items(body: LookupRequest, db: Session = Depends(get_db)) -> LookupResponse:
    """Order lấy tên, giá, trạng thái của danh sách món. Trả cả món tạm hết để Order tự quyết định."""
    rows, missing = catalog.lookup_menu_items(db, body.ids)
    return LookupResponse(
        items=[
            LookupItem(
                id=item.id,
                restaurant_id=item.restaurant_id,
                name=item.name,
                price=item.price,
                is_available=item.is_available,
                restaurant_is_active=restaurant_is_active,
            )
            for item, restaurant_is_active in rows
        ],
        missing_ids=missing,
    )
