from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    service_name: str = "gateway"
    log_level: str = "INFO"

    # Khóa dùng chung với Auth để xác minh JWT (HS256). Bắt buộc.
    jwt_secret: str
    # Fail closed if no token is configured; Compose supplies a separate secret.
    metrics_token: str = ""

    # URL nội bộ của các service (trong mạng Docker).
    auth_url: str = "http://auth-service:8000"
    restaurant_url: str = "http://restaurant-service:8000"
    order_url: str = "http://order-service:8000"
    payment_url: str = "http://payment-service:8000"
    delivery_url: str = "http://delivery-service:8000"

    # Thời gian chờ service phía dưới (giây). Đọc dài hơn vì một request tạo đơn
    # có thể đi qua nhiều service liên tiếp.
    upstream_connect_timeout: float = 2.0
    upstream_read_timeout: float = 30.0
    ready_check_timeout: float = 2.0

    @field_validator("jwt_secret")
    @classmethod
    def secret_must_be_long(cls, value: str) -> str:
        if len(value) < 32:
            raise ValueError(
                "JWT_SECRET phải dài ít nhất 32 ký tự. Sinh khóa: "
                "python -c \"import secrets; print(secrets.token_urlsafe(48))\""
            )
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
