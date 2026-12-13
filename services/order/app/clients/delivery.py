"""Client gọi Delivery Service."""
from datetime import datetime
from functools import lru_cache

from pydantic import BaseModel

from app.clients.base import ServiceClient, parse_response
from app.config import get_settings


class ShippingQuote(BaseModel):
    distance_km: int
    shipping_fee: int


class ShipmentEventInfo(BaseModel):
    status: str
    note: str | None = None
    created_at: datetime


class ShipmentInfo(BaseModel):
    id: int
    order_id: int
    status: str
    distance_km: int
    shipping_fee: int
    events: list[ShipmentEventInfo] = []


class DeliveryClient:
    def __init__(self, client: ServiceClient) -> None:
        self._client = client

    def quote(self, address: str) -> ShippingQuote:
        # Báo giá là hàm thuần (cùng địa chỉ cho cùng kết quả) nên retry an toàn.
        response = self._client.request(
            "POST", "/internal/shipping-fee", json={"address": address}, retries=2
        )
        return parse_response(response, ShippingQuote, "delivery")

    def create_shipment(self, order_id: int, address: str) -> ShipmentInfo:
        """Idempotent theo order_id (gọi lặp trả lại shipment cũ), nơi gọi tự quyết định retry."""
        response = self._client.request(
            "POST", "/internal/shipments", json={"order_id": order_id, "address": address}
        )
        return parse_response(
            response, ShipmentInfo, "delivery",
            expected=response.status_code if response.status_code in (200, 201) else 201,
        )

    def get_shipment(self, order_id: int) -> ShipmentInfo | None:
        response = self._client.request("GET", f"/internal/shipments/order/{order_id}")
        if response.status_code == 404:
            return None
        return parse_response(response, ShipmentInfo, "delivery")


@lru_cache
def get_delivery_client() -> DeliveryClient:
    return DeliveryClient(ServiceClient("delivery", get_settings().delivery_url))
