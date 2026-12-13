"""Danh sách trắng route được phép đi qua Gateway và mức truy cập của từng route.

Route nào không có trong danh sách thì bị từ chối (404), kể cả khi tiền tố tồn tại.
"""
import re
from dataclasses import dataclass
from enum import Enum


class Access(Enum):
    PUBLIC = "public"            # không cần token
    AUTHENTICATED = "authenticated"  # mọi role, cần token hợp lệ
    ADMIN = "admin"              # chỉ role admin


@dataclass(frozen=True)
class Rule:
    method: str
    pattern: re.Pattern
    access: Access


ID = r"\d+"


def _r(method: str, pattern: str, access: Access) -> Rule:
    return Rule(method, re.compile(f"^{pattern}$"), access)


P, A, ADM = Access.PUBLIC, Access.AUTHENTICATED, Access.ADMIN

RULES: list[Rule] = [
    # Auth
    _r("POST", "/auth/register", P),
    _r("POST", "/auth/login", P),
    _r("GET", "/auth/me", A),
    # Restaurant
    _r("GET", "/restaurants", P),
    _r("GET", f"/restaurants/{ID}", P),
    _r("GET", f"/restaurants/{ID}/menu", P),
    _r("POST", "/restaurants", ADM),
    _r("PUT", f"/restaurants/{ID}", ADM),
    _r("POST", f"/restaurants/{ID}/menu-items", ADM),
    _r("PUT", f"/menu-items/{ID}", ADM),
    _r("PATCH", f"/menu-items/{ID}/availability", ADM),
    # Order (Order tự kiểm tra chủ đơn và role chi tiết)
    _r("POST", "/orders", A),
    _r("GET", "/orders", A),
    _r("GET", f"/orders/{ID}", A),
    _r("POST", f"/orders/{ID}/cancel", A),
    _r("POST", f"/orders/{ID}/pay", A),
    _r("GET", f"/orders/{ID}/tracking", A),
    # Payment (webhook xác thực bằng chữ ký Stripe, không dùng JWT)
    _r("GET", f"/payments/order/{ID}", A),
    _r("POST", "/payments/webhook/stripe", P),
    _r("GET", "/payments/return", P),
    # Delivery
    _r("GET", "/shipments", ADM),
    _r("PATCH", f"/shipments/{ID}/status", ADM),
]


def match_rule(method: str, path: str) -> Rule | None:
    method = method.upper()
    for rule in RULES:
        if rule.method == method and rule.pattern.match(path):
            return rule
    return None
