"""Tính phí ship giả lập. Hàm thuần, không phụ thuộc FastAPI hay database."""
import hashlib

MIN_KM = 1
MAX_KM = 10


def distance_km(address: str) -> int:
    """Khoảng cách giả lập 1 đến 10 km, suy ra từ băm của địa chỉ.

    Cùng một địa chỉ (không phân biệt hoa thường và khoảng trắng hai đầu) luôn cho cùng kết quả,
    nên báo giá lúc tạo đơn và tạo shipment sau đó luôn khớp nhau.
    """
    digest = hashlib.md5(address.strip().lower().encode("utf-8"), usedforsecurity=False).hexdigest()
    return MIN_KM + int(digest, 16) % (MAX_KM - MIN_KM + 1)


def shipping_fee(km: int, *, base_fee: int, base_km: int, fee_per_km: int) -> int:
    """Phí cơ bản cho `base_km` km đầu, mỗi km vượt thêm tính `fee_per_km`."""
    if km <= base_km:
        return base_fee
    return base_fee + (km - base_km) * fee_per_km
