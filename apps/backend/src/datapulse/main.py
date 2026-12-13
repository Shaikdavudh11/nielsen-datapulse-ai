"""Composition root for the single FastAPI modular monolith."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from importlib.metadata import version

from fastapi import FastAPI, Response
from fastapi.exceptions import RequestValidationError
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import ValidationError
from pydantic_settings import SettingsError
from starlette.exceptions import HTTPException

from datapulse.api.probes import router as probes_router
from datapulse.api.v1.router import router as api_router
from datapulse.core.config import Settings
from datapulse.core.database import Database
from datapulse.core.errors import (
    ApplicationError,
    application_error_handler,
    http_error_handler,
    validation_error_handler,
)
from datapulse.core.logging import configure_logging
from datapulse.core.middleware import (
    ApplicationCORSMiddleware,
    RequestContextMiddleware,
    SafeErrorsMiddleware,
)
from datapulse.core.observability import DomainCollector, Observability
from datapulse.modules.health.service import ApplicationState
from datapulse.modules.telemetry.observations import snapshot
from datapulse.modules.telemetry.repository import TelemetryRepository

logger = logging.getLogger("datapulse.lifecycle")


def create_app(settings: Settings | None = None) -> FastAPI:
    try:
        settings = settings or Settings()
    except (ValidationError, SettingsError):
        raise RuntimeError(
            "Invalid DATAPULSE configuration. Review documented environment settings."
        ) from None
    configure_logging(settings.log_level)
    state = ApplicationState()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.database = Database(settings) if settings.database_url else None
        app.state.observability = Observability(settings.otlp_logs_endpoint)
        # Seed error counters so the first failure has a zero baseline for rate/increase.
        for path, operations in app.openapi()["paths"].items():
            for method in operations:
                if method in {"get", "post", "put", "patch", "delete", "head", "options"}:
                    for status in ("500", "503"):
                        app.state.observability.requests.labels(path, method.upper(), status).inc(0)
        app.state.observability.registry.register(
            DomainCollector(lambda: snapshot(app.state.database, settings.kafka_group))
        )
        app.state.consumer_health = (
            (lambda: TelemetryRepository(app.state.database).health(settings.kafka_group))
            if app.state.database
            else None
        )
        state.ready = True
        logger.info("application.started")
        try:
            yield
        finally:
            state.ready = False
            if app.state.database is not None:
                app.state.database.close()
            logger.info("application.stopped")
            app.state.observability.close()

    app = FastAPI(
        title="Nielsen DataPulse AI API",
        description=(
            "Independent portfolio project. Application health only; no Nielsen system access."
        ),
        version=version("nielsen-datapulse-backend"),
        lifespan=lifespan,
        docs_url="/docs" if settings.expose_docs else None,
        redoc_url="/redoc" if settings.expose_docs else None,
        openapi_url="/openapi.json" if settings.expose_docs else None,
        redirect_slashes=False,
    )
    app.state.settings = settings
    app.state.lifecycle = state
    app.add_exception_handler(ApplicationError, application_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, validation_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(HTTPException, http_error_handler)  # type: ignore[arg-type]
    app.include_router(probes_router)
    app.include_router(api_router)
    if settings.metrics_enabled:

        @app.get("/metrics", include_in_schema=False)
        def metrics() -> Response:
            return Response(
                generate_latest(app.state.observability.registry),
                headers={"Content-Type": CONTENT_TYPE_LATEST},
            )

    app.add_middleware(SafeErrorsMiddleware)
    # CORS wraps context/error handling so error responses also receive CORS headers.
    app.add_middleware(
        ApplicationCORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=[
            "Accept",
            "Content-Type",
            "X-Request-ID",
            "X-Datapulse-Role",
            "X-Datapulse-Actor",
        ],
        expose_headers=["X-Request-ID"],
    )
    # Outermost application middleware correlates even CORS preflight responses.
    app.add_middleware(RequestContextMiddleware)
    return app
