"""Logic nghiệp vụ nhà hàng và thực đơn, không phụ thuộc FastAPI."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import NotFoundError
from app.models import MenuItem, Restaurant
from app.schemas import (
    MenuItemCreate, MenuItemUpdate, PageParams, RestaurantCreate, RestaurantUpdate,
)


def _restaurant_not_found(restaurant_id: int) -> NotFoundError:
    return NotFoundError(f"Không tìm thấy nhà hàng {restaurant_id}", code="RESTAURANT_NOT_FOUND")


def _menu_item_not_found(item_id: int) -> NotFoundError:
    return NotFoundError(f"Không tìm thấy món {item_id}", code="MENU_ITEM_NOT_FOUND")


# ---------- nhà hàng ----------
def list_restaurants(db: Session, params: PageParams, include_inactive: bool):
    query = select(Restaurant)
    if not include_inactive:
        query = query.where(Restaurant.is_active.is_(True))
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(
        query.order_by(Restaurant.id).offset(params.offset).limit(params.page_size)
    ).all()
    return rows, total


def get_restaurant(db: Session, restaurant_id: int, *, include_inactive: bool) -> Restaurant:
    restaurant = db.get(Restaurant, restaurant_id)
    # Nhà hàng ngừng hoạt động coi như không tồn tại với người ngoài.
    if restaurant is None or (not restaurant.is_active and not include_inactive):
        raise _restaurant_not_found(restaurant_id)
    return restaurant


def create_restaurant(db: Session, data: RestaurantCreate) -> Restaurant:
    restaurant = Restaurant(**data.model_dump())
    db.add(restaurant)
    db.commit()
    db.refresh(restaurant)
    return restaurant


def update_restaurant(db: Session, restaurant_id: int, data: RestaurantUpdate) -> Restaurant:
    restaurant = get_restaurant(db, restaurant_id, include_inactive=True)
    for field, value in data.model_dump().items():
        setattr(restaurant, field, value)
    db.commit()
    db.refresh(restaurant)
    return restaurant


# ---------- món ----------
def list_menu(db: Session, restaurant_id: int, *, include_inactive: bool) -> list[MenuItem]:
    get_restaurant(db, restaurant_id, include_inactive=include_inactive)
    return list(
        db.scalars(
            select(MenuItem).where(MenuItem.restaurant_id == restaurant_id).order_by(MenuItem.id)
        ).all()
    )


def create_menu_item(db: Session, restaurant_id: int, data: MenuItemCreate) -> MenuItem:
    get_restaurant(db, restaurant_id, include_inactive=True)
    item = MenuItem(restaurant_id=restaurant_id, **data.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def get_menu_item(db: Session, item_id: int) -> MenuItem:
    item = db.get(MenuItem, item_id)
    if item is None:
        raise _menu_item_not_found(item_id)
    return item


def update_menu_item(db: Session, item_id: int, data: MenuItemUpdate) -> MenuItem:
    item = get_menu_item(db, item_id)
    for field, value in data.model_dump().items():
        setattr(item, field, value)
    db.commit()
    db.refresh(item)
    return item


def set_availability(db: Session, item_id: int, is_available: bool) -> MenuItem:
    item = get_menu_item(db, item_id)
    item.is_available = is_available
    db.commit()
    db.refresh(item)
    return item


# ---------- nội bộ ----------
def lookup_menu_items(db: Session, ids: list[int]):
    """Trả (các dòng (MenuItem, restaurant_is_active), các id không tồn tại)."""
    unique_ids = sorted(set(ids))
    rows = db.execute(
        select(MenuItem, Restaurant.is_active)
        .join(Restaurant, MenuItem.restaurant_id == Restaurant.id)
        .where(MenuItem.id.in_(unique_ids))
        .order_by(MenuItem.id)
    ).all()
    found = {item.id for item, _ in rows}
    return rows, [i for i in unique_ids if i not in found]
