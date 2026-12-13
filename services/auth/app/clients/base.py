"""Client HTTP đồng bộ để gọi service khác: timeout, retry GET, đếm lỗi."""
import logging
import time

import httpx
from pydantic import BaseModel, ValidationError

from app.config import get_settings
from app.errors import BadGatewayError, ServiceUnavailableError
from app.logging_config import request_id_ctx
from app.metrics import INTER_SERVICE_ERRORS

logger = logging.getLogger(__name__)


class ServiceClient:
    """Dùng: client = ServiceClient("restaurant", settings_url); client.request("GET", "/x").

    - Không kết nối được hoặc quá thời gian chờ: ServiceUnavailableError (503).
    - Service trả 5xx: BadGatewayError (502).
    - Mã 2xx và 4xx được trả về để nơi gọi tự xử lý.
    - Chỉ GET được retry mặc định; POST/PATCH phải truyền retries rõ ràng
      và chỉ khi endpoint đích đã thiết kế idempotent.
    """

    def __init__(
        self,
        target: str,
        base_url: str,
        *,
        transport: httpx.BaseTransport | None = None,
        backoff_seconds: float = 0.2,
    ) -> None:
        settings = get_settings()
        self.target = target
        self.backoff_seconds = backoff_seconds
        self._client = httpx.Client(
            base_url=base_url,
            timeout=httpx.Timeout(
                settings.http_read_timeout, connect=settings.http_connect_timeout
            ),
            headers={"X-Internal-Key": settings.internal_api_key},
            transport=transport,
        )

    def request(
        self,
        method: str,
        path: str,
        *,
        json: dict | None = None,
        params: dict | None = None,
        retries: int | None = None,
    ) -> httpx.Response:
        method = method.upper()
        if retries is None:
            retries = 2 if method == "GET" else 0
        headers = {"X-Request-ID": request_id_ctx.get()}

        last_reason = "unknown"
        for attempt in range(retries + 1):
            if attempt:
                time.sleep(self.backoff_seconds * (2 ** (attempt - 1)))
            try:
                response = self._client.request(
                    method, path, json=json, params=params, headers=headers
                )
            except httpx.ConnectError:
                last_reason = "connect"
            except httpx.TimeoutException:
                last_reason = "timeout"
            except httpx.HTTPError:
                last_reason = "connect"
            else:
                if response.status_code >= 500:
                    INTER_SERVICE_ERRORS.labels(self.target, "5xx").inc()
                    logger.warning(
                        "%s trả %s cho %s %s", self.target, response.status_code, method, path
                    )
                    if attempt == retries:
                        raise BadGatewayError(
                            f"Service {self.target} trả lỗi",
                            code="UPSTREAM_ERROR",
                            details={"target": self.target, "status": response.status_code},
                        )
                    continue
                return response

            INTER_SERVICE_ERRORS.labels(self.target, last_reason).inc()
            logger.warning(
                "Gọi %s thất bại (%s) %s %s", self.target, last_reason, method, path
            )

        raise ServiceUnavailableError(
            f"Service {self.target} không phản hồi",
            code="UPSTREAM_UNAVAILABLE",
            details={"target": self.target, "reason": last_reason},
        )

    def close(self) -> None:
        self._client.close()


def parse_response(response: httpx.Response, model: type[BaseModel], target: str, expected: int = 200):
    """Kiểm tra mã trạng thái và cấu trúc JSON do service khác trả về.

    Sai mã hoặc sai cấu trúc đều là lỗi của phía dưới nên trả 502, không để lọt dữ liệu lạ vào nghiệp vụ.
    """
    if response.status_code != expected:
        raise BadGatewayError(
            f"Service {target} trả mã {response.status_code}",
            code="UPSTREAM_ERROR",
            details={"target": target, "status": response.status_code},
        )
    try:
        return model.model_validate_json(response.content)
    except ValidationError:
        raise BadGatewayError(
            f"Service {target} trả dữ liệu không hợp lệ",
            code="UPSTREAM_BAD_RESPONSE",
            details={"target": target},
        ) from None
