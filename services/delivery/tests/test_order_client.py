"""OrderClient của Delivery: báo DELIVERING/DELIVERED, thử lại có giới hạn."""
import json

import httpx

from app.clients.base import ServiceClient
from app.clients.order import OrderClient
from app.config import get_settings


def make(handler):
    get_settings().order_callback_backoff = 0
    return OrderClient(ServiceClient("order", "http://x", transport=httpx.MockTransport(handler), backoff_seconds=0))


def test_reports_delivery_status():
    seen = {}

    def handler(request):
        seen.update(path=request.url.path, method=request.method, body=json.loads(request.content))
        return httpx.Response(200, json={"order_status": "DELIVERING", "result": "updated"})

    assert make(handler).report_delivery(12, "DELIVERING") is True
    assert seen == {"path": "/internal/orders/12/delivery-status", "method": "PATCH", "body": {"status": "DELIVERING"}}


def test_gives_up_after_three_attempts():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        return httpx.Response(500, json={})

    assert make(handler).report_delivery(12, "DELIVERED") is False and calls["n"] == 3
