import pytest

from app.services.shipping import distance_km, shipping_fee
from tests.conftest import INTERNAL

FEE = dict(base_fee=12000, base_km=3, fee_per_km=4000)


# ---------- công thức phí ----------
@pytest.mark.parametrize(
    "km, expected",
    [(1, 12000), (2, 12000), (3, 12000), (4, 16000), (5, 20000), (7, 28000), (10, 40000)],
)
def test_fee_formula(km, expected):
    assert shipping_fee(km, **FEE) == expected


def test_fee_uses_configuration():
    assert shipping_fee(5, base_fee=10000, base_km=2, fee_per_km=1000) == 13000


# ---------- khoảng cách giả lập ----------
# Giá trị mốc: nếu ai đổi thuật toán, các số trong tài liệu và báo cáo sẽ lệch, test này báo ngay.
@pytest.mark.parametrize(
    "address, km",
    [
        ("19 Nguyen Huu Tho, Quan 7", 7),
        ("12 Nguyen Hue, Quan 1", 10),
        ("1 Duong Thu, Quan 1", 4),
        ("Dia chi A", 1),
        ("Dia chi B", 9),
    ],
)
def test_distance_golden_values(address, km):
    assert distance_km(address) == km


def test_distance_ignores_case_and_outer_spaces():
    assert distance_km("  19 NGUYEN HUU THO, QUAN 7  ") == distance_km("19 Nguyen Huu Tho, Quan 7")


def test_distance_is_always_between_1_and_10_and_covers_range():
    values = {distance_km(f"so {i} duong thu") for i in range(500)}
    assert values == set(range(1, 11))


def test_distance_handles_vietnamese_text():
    assert 1 <= distance_km("45 Lê Văn Sỹ, Quận 3, TP.HCM") <= 10


# ---------- endpoint nội bộ ----------
def quote(client, address, headers=INTERNAL):
    return client.post("/internal/shipping-fee", json={"address": address}, headers=headers)


def test_quote_returns_distance_and_fee(client):
    r = quote(client, "19 Nguyen Huu Tho, Quan 7")
    assert r.status_code == 200
    assert r.json() == {"distance_km": 7, "shipping_fee": 28000}


def test_quote_is_deterministic(client):
    assert quote(client, "12 Nguyen Hue, Quan 1").json() == quote(client, " 12 NGUYEN HUE, QUAN 1 ").json()


def test_quote_requires_internal_key(client):
    assert quote(client, "19 Nguyen Huu Tho", headers={}).status_code == 403
    assert quote(client, "19 Nguyen Huu Tho", headers={"X-Internal-Key": "wrong"}).status_code == 403


@pytest.mark.parametrize("body", [{}, {"address": ""}, {"address": "abc"}, {"address": "    "}, {"address": "x" * 256}, {"address": 12345678}])
def test_quote_validation(client, body):
    r = client.post("/internal/shipping-fee", json=body, headers=INTERNAL)
    assert r.status_code == 422 and r.json()["code"] == "VALIDATION_ERROR"
