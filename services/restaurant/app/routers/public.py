"""Endpoint công khai và quản trị của Restaurant (đi qua Gateway)."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import CurrentUser, get_optional_user, require_role
from app.models import MenuItem, Restaurant
from app.schemas import (
    AvailabilityUpdate, MenuItemCreate, MenuItemOut, MenuItemUpdate, Page, PageParams,
    RestaurantCreate, RestaurantOut, RestaurantUpdate,
)
from app.services import catalog

router = APIRouter(tags=["restaurants"])
admin_only = require_role("admin")


def _is_admin(user: CurrentUser | None) -> bool:
    return user is not None and user.is_admin


@router.get("/restaurants", response_model=Page[RestaurantOut])
def list_restaurants(
    include_inactive: bool = Query(default=False, description="Chỉ có tác dụng với admin"),
    params: PageParams = Depends(),
    user: CurrentUser | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    rows, total = catalog.list_restaurants(db, params, include_inactive and _is_admin(user))
    return Page(items=rows, total=total, page=params.page, page_size=params.page_size)


@router.get("/restaurants/{restaurant_id}", response_model=RestaurantOut)
def get_restaurant(
    restaurant_id: int,
    user: CurrentUser | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> Restaurant:
    return catalog.get_restaurant(db, restaurant_id, include_inactive=_is_admin(user))


@router.get("/restaurants/{restaurant_id}/menu", response_model=list[MenuItemOut])
def get_menu(
    restaurant_id: int,
    user: CurrentUser | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> list[MenuItem]:
    """Mọi món của nhà hàng, kể cả món tạm hết (cờ `is_available`)."""
    return catalog.list_menu(db, restaurant_id, include_inactive=_is_admin(user))


@router.post("/restaurants", response_model=RestaurantOut, status_code=201)
def create_restaurant(
    body: RestaurantCreate,
    _: CurrentUser = Depends(admin_only),
    db: Session = Depends(get_db),
) -> Restaurant:
    return catalog.create_restaurant(db, body)


@router.put("/restaurants/{restaurant_id}", response_model=RestaurantOut)
def update_restaurant(
    restaurant_id: int,
    body: RestaurantUpdate,
    _: CurrentUser = Depends(admin_only),
    db: Session = Depends(get_db),
) -> Restaurant:
    return catalog.update_restaurant(db, restaurant_id, body)


@router.post("/restaurants/{restaurant_id}/menu-items", response_model=MenuItemOut, status_code=201)
def create_menu_item(
    restaurant_id: int,
    body: MenuItemCreate,
    _: CurrentUser = Depends(admin_only),
    db: Session = Depends(get_db),
) -> MenuItem:
    return catalog.create_menu_item(db, restaurant_id, body)


@router.put("/menu-items/{item_id}", response_model=MenuItemOut)
def update_menu_item(
    item_id: int,
    body: MenuItemUpdate,
    _: CurrentUser = Depends(admin_only),
    db: Session = Depends(get_db),
) -> MenuItem:
    return catalog.update_menu_item(db, item_id, body)


@router.patch("/menu-items/{item_id}/availability", response_model=MenuItemOut)
def set_availability(
    item_id: int,
    body: AvailabilityUpdate,
    _: CurrentUser = Depends(admin_only),
    db: Session = Depends(get_db),
) -> MenuItem:
    """Bật/tắt trạng thái còn hàng của một món."""
    return catalog.set_availability(db, item_id, body.is_available)
