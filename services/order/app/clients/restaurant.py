"""Client gọi Restaurant Service."""
from functools import lru_cache

from pydantic import BaseModel

from app.clients.base import ServiceClient, parse_response
from app.config import get_settings


class MenuItemInfo(BaseModel):
    id: int
    restaurant_id: int
    name: str
    price: int
    is_available: bool
    restaurant_is_active: bool


class LookupResult(BaseModel):
    items: list[MenuItemInfo]
    missing_ids: list[int]


class RestaurantClient:
    def __init__(self, client: ServiceClient) -> None:
        self._client = client

    def lookup(self, ids: list[int]) -> LookupResult:
        # Truy vấn thuần đọc nên retry an toàn (kể cả khi kết nối cũ trong pool đã chết).
        response = self._client.request(
            "POST", "/internal/menu-items/lookup", json={"ids": ids}, retries=2
        )
        return parse_response(response, LookupResult, "restaurant")


@lru_cache
def get_restaurant_client() -> RestaurantClient:
    return RestaurantClient(ServiceClient("restaurant", get_settings().restaurant_url))
