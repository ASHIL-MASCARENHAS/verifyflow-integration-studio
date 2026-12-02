"""VerifyFlow Integration Studio FastAPI application entrypoint."""
from __future__ import annotations

import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import v1_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, correlation_id_var
from app.db.base import Base
from app.db.seed import seed_demo_records
import app.db.session as db_session
from app.db.session import SessionLocal, check_db_health
from app.schemas.common import HealthResponse, ReadinessResponse
from app.workers.retry_scheduler import retry_scheduler

logger = logging.getLogger("verifyflow.app")


def init_database() -> None:
    """Create schema tables if not already migrated and seed demo data when enabled."""
    import app.models  # noqa: F401

    Base.metadata.create_all(bind=db_session.engine)
    with SessionLocal() as db:
        seed_demo_records(db)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    configure_logging(settings.log_level)
    logger.info("Starting VerifyFlow API in %s mode", settings.app_env)
    init_database()
    retry_scheduler.start()
    try:
        yield
    finally:
        await retry_scheduler.stop()
        logger.info("VerifyFlow API shutdown complete")


def create_app() -> FastAPI:
    settings = get_settings()
    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Enterprise identity-verification integration simulator (synthetic data only). "
            "Demonstrates asynchronous decisioning, idempotency, HMAC-SHA256 webhook signing, "
            "exponential backoff retries, and dead-letter triage."
        ),
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list or ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Correlation-ID", "X-Idempotent-Replay"],
    )

    @application.middleware("http")
    async def attach_correlation_id(request: Request, call_next):
        corr_id = request.headers.get("X-Correlation-ID") or f"corr_{uuid.uuid4().hex[:12]}"
        token = correlation_id_var.set(corr_id)
        try:
            response = await call_next(request)
            response.headers["X-Correlation-ID"] = corr_id
            return response
        finally:
            correlation_id_var.reset(token)

    register_exception_handlers(application)

    @application.get("/health", response_model=HealthResponse, tags=["System"])
    def health() -> HealthResponse:
        return HealthResponse(
            status="healthy",
            service="verifyflow-api",
            environment=settings.app_env,
            version=settings.app_version,
        )

    @application.get("/ready", response_model=ReadinessResponse, tags=["System"])
    def ready() -> ReadinessResponse:
        if not check_db_health():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Database connectivity check failed.",
            )
        return ReadinessResponse(
            status="ready",
            database="connected",
            worker="active" if retry_scheduler.is_running else "standby",
        )

    application.include_router(v1_router, prefix=settings.api_v1_prefix)
    return application


app = create_app()
