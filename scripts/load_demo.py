#!/usr/bin/env python3
"""Tạo lưu lượng mẫu để biểu đồ Grafana chuyển động khi demo.

Mỗi vòng: xem nhà hàng và menu, tạo một đơn (tạo phiên Stripe test), rồi hủy đơn.
Chỉ dùng thư viện chuẩn của Python.

Chạy:  python scripts/load_demo.py --count 30 --interval 1
Biến:  GATEWAY_URL (mặc định http://localhost:8000), CUSTOMER_EMAIL, CUSTOMER_PASSWORD
       (mặc định lấy tài khoản mẫu customer@foodapp.local / Customer@123).
"""
import argparse
import json
import os
import time
import urllib.error
import urllib.request
from getpass import getpass


def call(base, method, path, body=None, token=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"null")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--count", type=int, default=20, help="số vòng lặp (mặc định 20)")
    ap.add_argument("--interval", type=float, default=1.0, help="giây giữa hai vòng (mặc định 1)")
    ap.add_argument("--keep", action="store_true", help="không hủy đơn sau khi tạo")
    args = ap.parse_args()

    base = os.environ.get("GATEWAY_URL", "http://localhost:8000").rstrip("/")
    email = os.environ.get("CUSTOMER_EMAIL", "customer@foodapp.local")
    password = os.environ.get("CUSTOMER_PASSWORD") or getpass(
    "Customer password: "
	)

    status, body = call(base, "POST", "/auth/login", {"email": email, "password": password})
    if status != 200:
        raise SystemExit(f"Đăng nhập thất bại ({status}): {body}")
    token = body["access_token"]

    ok = failed = 0
    for i in range(1, args.count + 1):
        s1, restaurants = call(base, "GET", "/restaurants")
        rid = restaurants["items"][0]["id"] if s1 == 200 and restaurants["items"] else None
        s2, menu = call(base, "GET", f"/restaurants/{rid}/menu") if rid else (0, None)
        items = (menu["items"] if isinstance(menu, dict) else menu) if s2 == 200 else []
        if not items:
            print(f"[{i}] không đọc được menu"); failed += 1; time.sleep(args.interval); continue

        s3, order = call(base, "POST", "/orders", {
            "items": [{"menu_item_id": items[0]["id"], "quantity": 1 + i % 3}],
            "delivery_address": f"{i} Nguyen Hue, Quan 1",
        }, token)
        if s3 != 201:
            print(f"[{i}] tạo đơn lỗi {s3}: {order}"); failed += 1
        else:
            msg = f"[{i}] đơn #{order['id']} {order['status']} tổng {order['total_amount']}"
            if not args.keep:
                s4, _ = call(base, "POST", f"/orders/{order['id']}/cancel", None, token)
                msg += f", hủy -> {s4}"
            print(msg); ok += 1
        time.sleep(args.interval)
    print(f"Xong: {ok} vòng thành công, {failed} lỗi")


if __name__ == "__main__":
    main()
