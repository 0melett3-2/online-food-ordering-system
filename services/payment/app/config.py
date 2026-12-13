"""Cấu hình đọc từ biến môi trường (không đọc file .env trong container)."""
from functools import lru_cache

from pydantic import Field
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

    # ---- Riêng Payment ----
    order_url: str = "http://order-service:8000"
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""
    # vnd: truyền thẳng số VND làm unit_amount. usd: quy đổi cố định (xem mục 10.3 của đặc tả).
    payment_currency: str = "vnd"
    vnd_per_usd: int = 25000
    # URL công khai (ngrok) để Stripe chuyển khách về sau khi thanh toán.
    public_base_url: str = "http://localhost:8000"
    # Stripe yêu cầu phiên sống tối thiểu 30 phút.
    checkout_ttl_minutes: int = Field(default=60, ge=35, le=1440)
    # Báo kết quả cho Order: số lần thử và thời gian chờ ban đầu (nhân đôi mỗi lần).
    order_callback_attempts: int = 3
    order_callback_backoff: float = 1.0


@lru_cache
def get_settings() -> Settings:
    return Settings()
