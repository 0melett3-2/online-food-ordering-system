"""Cấu hình đọc từ biến môi trường (không đọc file .env trong container)."""
from functools import lru_cache

from pydantic import field_validator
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

    # ---- Riêng Auth ----
    jwt_secret: str
    jwt_expire_minutes: int = 60
    bcrypt_rounds: int = 12

    # Tài khoản mẫu: chỉ tạo khi bảng users còn rỗng và cả email lẫn mật khẩu được đặt.
    seed_admin_email: str | None = None
    seed_admin_password: str | None = None
    seed_customer_email: str | None = None
    seed_customer_password: str | None = None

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
