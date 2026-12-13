"""OrderClient của Payment: báo kết quả thanh toán, thử lại có giới hạn."""
import json

import httpx

from app.clients.base import ServiceClient
from app.clients.order import OrderClient
from app.config import get_settings


def make(handler):
    get_settings().order_callback_backoff = 0
    return OrderClient(ServiceClient("order", "http://x", transport=httpx.MockTransport(handler), backoff_seconds=0))


def test_reports_status_with_payment_id():
    seen = {}

    def handler(request):
        seen.update(path=request.url.path, method=request.method, body=json.loads(request.content))
        return httpx.Response(200, json={"order_status": "PAID", "result": "updated"})

    assert make(handler).report_payment(12, 5, "SUCCEEDED") is True
    assert seen == {"path": "/internal/orders/12/payment-status", "method": "PATCH",
                    "body": {"status": "SUCCEEDED", "payment_id": 5}}


def test_retries_up_to_three_times_then_gives_up():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        raise httpx.ConnectError("down")

    assert make(handler).report_payment(12, 5, "FAILED") is False
    assert calls["n"] == 3


def test_recovers_when_order_comes_back_on_second_try():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        return httpx.Response(503, json={}) if calls["n"] == 1 else httpx.Response(200, json={})

    assert make(handler).report_payment(12, 5, "SUCCEEDED") is True and calls["n"] == 2


def test_non_200_replies_count_as_failure():
    assert make(lambda r: httpx.Response(404, json={})).report_payment(12, 5, "SUCCEEDED") is False
