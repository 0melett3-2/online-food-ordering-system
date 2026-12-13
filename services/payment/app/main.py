import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import models  # noqa: F401  (đăng ký model với Base)
from app.config import get_settings
from app.database import Base, SessionLocal, engine, wait_for_db
from app.errors import register_exception_handlers
from app.logging_config import configure_logging
from app.metrics import setup_metrics
from app.migrations import migrate
from app.middleware import RequestContextMiddleware
from app.routers import internal, public, system
from app.seed import run_seed

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    wait_for_db()
    Base.metadata.create_all(bind=engine)
    migrate(engine)
    with SessionLocal() as db:
        run_seed(db)
    logger.info("Service khởi động xong")
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.service_name, settings.log_level)

    app = FastAPI(
        title=f"{settings.service_name} service",
        version="1.0.0",
        lifespan=lifespan,
    )
    app.add_middleware(RequestContextMiddleware)
    register_exception_handlers(app)
    setup_metrics(app)

    app.include_router(system.router)
    app.include_router(internal.router)
    app.include_router(public.router)
    return app


app = create_app()
