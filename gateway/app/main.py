import asyncio
import logging
import secrets
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request, Response
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse, JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app.config import get_settings
from app.errors import NotFoundError, ServiceUnavailableError, register_exception_handlers
from app.logging_config import configure_logging
from app.metrics import setup_metrics
from app.openapi_merge import merge_openapi
from app.middleware import RequestContextMiddleware
from app.proxy import router as proxy_router
from app.routes import all_upstreams, build_route_table

logger = logging.getLogger(__name__)


def create_app(transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    settings = get_settings()
    configure_logging(settings.service_name, settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.http = httpx.AsyncClient(
            transport=transport,
            timeout=httpx.Timeout(
                settings.upstream_read_timeout, connect=settings.upstream_connect_timeout
            ),
        )
        logger.info("Gateway khởi động xong")
        yield
        await app.state.http.aclose()

    # openapi_url/docs_url tắt để tự phục vụ bản OpenAPI đã gộp ở dưới.
    app = FastAPI(
        title="API Gateway", version="1.0.0", lifespan=lifespan,
        openapi_url=None, docs_url=None, redoc_url=None,
    )
    app.state.routes = build_route_table(settings)
    app.state.jwt_secret = settings.jwt_secret
    app.add_middleware(RequestContextMiddleware)
    register_exception_handlers(app)
    setup_metrics(app)

    @app.get("/health", tags=["system"])
    def health() -> dict:
        return {"status": "ok", "service": settings.service_name}

    @app.get("/ready", tags=["system"])
    async def ready(request: Request) -> JSONResponse:
        """Gọi /health của từng service. 503 nếu có service không phản hồi."""
        upstreams = all_upstreams(settings)

        async def check(name: str, url: str) -> tuple[str, str]:
            try:
                r = await request.app.state.http.get(
                    url.rstrip("/") + "/health",
                    timeout=settings.ready_check_timeout,
                )
                return name, "up" if r.status_code == 200 else "down"
            except httpx.HTTPError:
                return name, "down"

        results = dict(await asyncio.gather(*(check(n, u.url) for n, u in upstreams.items())))
        all_up = all(v == "up" for v in results.values())
        body = {"status": "ready" if all_up else "degraded", "services": results}
        if not all_up:
            raise ServiceUnavailableError(
                "Có service chưa sẵn sàng", code="SERVICES_DEGRADED", details=body
            )
        return JSONResponse(body)

    @app.get("/metrics", include_in_schema=False)
    def metrics(request: Request) -> Response:
        # Only Prometheus can scrape Gateway. Proxy headers are not authentication.
        supplied = request.headers.get("authorization", "")
        expected = f"Bearer {settings.metrics_token}"
        if ("x-forwarded-for" in request.headers or not settings.metrics_token
                or not secrets.compare_digest(supplied.encode(), expected.encode())):
            raise NotFoundError("Không tìm thấy đường dẫn")
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    @app.get("/openapi.json", include_in_schema=False)
    async def openapi_json(request: Request) -> JSONResponse:
        """OpenAPI gộp của mọi service. Service nào chưa sẵn sàng thì bỏ qua và không lưu đệm bản thiếu."""
        cached = getattr(request.app.state, "merged_openapi", None)
        if cached is not None:
            return JSONResponse(cached)
        docs: dict[str, dict] = {}
        for name, upstream in all_upstreams(settings).items():
            try:
                r = await request.app.state.http.get(
                    upstream.url.rstrip("/") + "/openapi.json", timeout=settings.ready_check_timeout
                )
                if r.status_code == 200:
                    docs[name] = r.json()
            except (httpx.HTTPError, ValueError):
                logger.warning("Không đọc được OpenAPI của %s", name)
        merged = merge_openapi(docs)
        if len(docs) == len(all_upstreams(settings)):
            request.app.state.merged_openapi = merged
        return JSONResponse(merged)

    @app.get("/docs", include_in_schema=False)
    def swagger_ui() -> HTMLResponse:
        return get_swagger_ui_html(openapi_url="/openapi.json", title="Food Ordering API")

    app.include_router(proxy_router)  # phải đăng ký cuối: bắt mọi đường dẫn còn lại
    return app


app = create_app()
