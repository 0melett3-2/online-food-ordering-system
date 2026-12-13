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


@lru_cache
def get_settings() -> Settings:
    return Settings()
