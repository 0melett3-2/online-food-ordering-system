"""Bảng định tuyến theo tiền tố đường dẫn. Mặc định từ chối mọi đường dẫn không có trong bảng."""
from dataclasses import dataclass

from app.config import Settings


@dataclass(frozen=True)
class Upstream:
    name: str
    url: str


def build_route_table(settings: Settings) -> list[tuple[str, Upstream]]:
    auth = Upstream("auth", settings.auth_url)
    restaurant = Upstream("restaurant", settings.restaurant_url)
    order = Upstream("order", settings.order_url)
    payment = Upstream("payment", settings.payment_url)
    delivery = Upstream("delivery", settings.delivery_url)
    return [
        ("/auth", auth),
        ("/restaurants", restaurant),
        ("/menu-items", restaurant),
        ("/orders", order),
        ("/payments", payment),
        ("/shipments", delivery),
    ]


def all_upstreams(settings: Settings) -> dict[str, Upstream]:
    return {u.name: u for _, u in build_route_table(settings)}


def resolve(path: str, table: list[tuple[str, Upstream]]) -> Upstream | None:
    for prefix, upstream in table:
        if path == prefix or path.startswith(prefix + "/"):
            return upstream
    return None


def is_safe_path(path: str) -> bool:
    """Từ chối đường dẫn có đoạn "." hoặc ".." (kể cả dạng %2e%2e đã được giải mã)
    để không thể vòng qua bảng định tuyến tới /internal/*."""
    return not any(segment in {".", ".."} for segment in path.split("/"))
