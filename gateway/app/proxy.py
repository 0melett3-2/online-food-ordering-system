"""Chuyển tiếp request tới service phía dưới, giữ nguyên method, đường dẫn, query và body thô."""
import logging

import httpx
from fastapi import APIRouter, Request, Response

from app.errors import ForbiddenError, NotFoundError, ServiceUnavailableError, UnauthorizedError
from app.logging_config import request_id_ctx
from app.metrics import AUTH_FAILURES, UPSTREAM_ERRORS, UPSTREAM_REQUESTS
from app.routes import is_safe_path, resolve
from app.rules import Access, Rule, match_rule
from app.security import Identity, TokenError, decode_token, parse_authorization

logger = logging.getLogger(__name__)
router = APIRouter()

# Header không chuyển tiếp: hop-by-hop, host/content-length (httpx tự đặt lại).
HOP_BY_HOP = {
    "connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
    "te", "trailers", "transfer-encoding", "upgrade", "host", "content-length",
}
# Danh tính chỉ do Gateway đặt (từ JWT); không bao giờ tin giá trị client gửi.
# Authorization cũng không chuyển tiếp: service phía dưới không cần token.
IDENTITY_HEADERS = {"x-user-id", "x-user-role", "x-internal-key", "authorization"}
# httpx đã giải nén body, nên không báo lại encoding/length cũ cho client.
STRIP_RESPONSE = HOP_BY_HOP | {"content-encoding"}

METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"]


def forward_headers(request: Request, identity: Identity | None) -> dict[str, str]:
    headers = {
        k: v
        for k, v in request.headers.items()
        if k.lower() not in HOP_BY_HOP and k.lower() not in IDENTITY_HEADERS
    }
    headers["x-request-id"] = request_id_ctx.get()
    if identity is not None:
        headers["x-user-id"] = identity.user_id
        headers["x-user-role"] = identity.role
    return headers


def authenticate(request: Request, rule: Rule) -> Identity | None:
    """Áp quy tắc truy cập. Route PUBLIC vẫn nhận danh tính nếu client gửi token hợp lệ
    (để service biết admin đang gọi); token sai trên route PUBLIC được coi là ẩn danh."""
    secret = request.app.state.jwt_secret
    try:
        token = parse_authorization(request.headers.get("authorization"))
        identity = decode_token(token, secret) if token else None
    except TokenError as exc:
        if rule.access is Access.PUBLIC:
            return None
        AUTH_FAILURES.labels(exc.reason).inc()
        logger.info("Từ chối token (%s): %s %s", exc.reason, request.method, request.url.path)
        code = "TOKEN_EXPIRED" if exc.reason == "expired" else "INVALID_TOKEN"
        message = "Token đã hết hạn" if exc.reason == "expired" else "Token không hợp lệ"
        raise UnauthorizedError(
            message, code=code, headers={"WWW-Authenticate": 'Bearer error="invalid_token"'}
        ) from None

    if rule.access is Access.PUBLIC:
        return identity
    if identity is None:
        AUTH_FAILURES.labels("missing").inc()
        raise UnauthorizedError(
            "Cần đăng nhập để thực hiện thao tác này",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if rule.access is Access.ADMIN and identity.role != "admin":
        AUTH_FAILURES.labels("forbidden").inc()
        logger.info("Từ chối quyền: user %s role %s gọi %s %s", identity.user_id, identity.role, request.method, request.url.path)
        raise ForbiddenError("Không đủ quyền thực hiện thao tác này")
    return identity


@router.api_route("/{full_path:path}", methods=METHODS, include_in_schema=False)
async def proxy(request: Request, full_path: str) -> Response:
    path = request.url.path
    upstream = resolve(path, request.app.state.routes)
    rule = match_rule(request.method, path)
    if upstream is None or rule is None or not is_safe_path(path):
        raise NotFoundError("Không tìm thấy đường dẫn")
    identity = authenticate(request, rule)

    # Dùng đường dẫn thô để giữ nguyên việc mã hóa %xx khi chuyển tiếp.
    raw_path = (request.scope.get("raw_path") or path.encode()).decode("latin-1")
    url = upstream.url.rstrip("/") + raw_path
    if request.url.query:
        url += "?" + request.url.query

    body = await request.body()  # byte nguyên vẹn: webhook Stripe cần để xác minh chữ ký
    client: httpx.AsyncClient = request.app.state.http

    try:
        upstream_response = await client.request(
            request.method, url, content=body, headers=forward_headers(request, identity)
        )
    except httpx.TimeoutException:
        reason = "timeout"
    except httpx.HTTPError:
        reason = "connect"
    else:
        UPSTREAM_REQUESTS.labels(upstream.name, str(upstream_response.status_code)).inc()
        headers = {
            k: v
            for k, v in upstream_response.headers.items()
            if k.lower() not in STRIP_RESPONSE
        }
        return Response(
            content=upstream_response.content,
            status_code=upstream_response.status_code,
            headers=headers,
        )

    UPSTREAM_ERRORS.labels(upstream.name, reason).inc()
    logger.warning("Không gọi được %s (%s): %s %s", upstream.name, reason, request.method, path)
    raise ServiceUnavailableError(
        f"Service {upstream.name} không phản hồi",
        code="UPSTREAM_UNAVAILABLE",
        details={"service": upstream.name, "reason": reason},
    )
