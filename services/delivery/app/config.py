"""Cấu hình đọc từ biến môi trường (không đọc file .env trong container)."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    service_name: str = "service"
    log_level: str = "INFO"

    # Bắt buộc: chuỗi kết nối và khóa nội bộ. Thiếu thì service không khởi động.
    database_url: str
    internal_api_key: str

    # Chờ database khi khởi động (giây).
    db_connect_retries: int = 30
    db_connect_retry_delay: float = 2.0

    # Gọi giữa các service (giây).
    http_connect_timeout: float = 2.0
    http_read_timeout: float = 5.0

    # ---- Riêng Delivery ----
    order_url: str = "http://order-service:8000"
    # Báo Order khi shipment DELIVERING/DELIVERED: số lần thử và thời gian chờ ban đầu (nhân đôi mỗi lần).
    order_callback_attempts: int = 3
    order_callback_backoff: float = 1.0

    # Công thức phí ship
    shipping_base_fee: int = 12000   # phí cho quãng đường đầu
    shipping_base_km: int = 3        # số km đầu tiên tính phí cơ bản
    shipping_fee_per_km: int = 4000  # mỗi km vượt thêm


@lru_cache
def get_settings() -> Settings:
    return Settings()
