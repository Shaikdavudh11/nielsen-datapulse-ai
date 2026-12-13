"""Request correlation, safe errors, and access logging for one ASGI application."""

import logging
from contextlib import nullcontext
from time import perf_counter
from uuid import UUID, uuid4

from opentelemetry.trace import StatusCode
from starlette.datastructures import Headers, MutableHeaders
from starlette.middleware.cors import CORSMiddleware
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from datapulse.core.errors import ErrorDetail, error_response

logger = logging.getLogger("datapulse.http")


DOCS_PATHS = frozenset({"/docs", "/docs/oauth2-redirect", "/redoc"})
DOCS_CSP = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://fonts.googleapis.com; "
    "font-src 'self' https://fonts.gstatic.com https://cdn.jsdelivr.net data:; "
    "img-src 'self' data: https://fastapi.tiangolo.com https://cdn.jsdelivr.net; "
    "connect-src 'self'; "
    "worker-src 'self' blob:; "
    "frame-ancestors 'none'; "
    "base-uri 'self'"
)
STRICT_API_CSP = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'"


class RequestContextMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        started = perf_counter()
        request_id = str(uuid4())
        invalid_id = False
        supplied_id = Headers(scope=scope).get("x-request-id")
        if supplied_id is not None:
            try:
                request_id = str(UUID(supplied_id))
            except ValueError:
                invalid_id = True
        scope.setdefault("state", {})["request_id"] = request_id
        scope["state"]["invalid_request_id"] = invalid_id
        status_code = 500

        async def send_with_context(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = request_id
                headers["X-Content-Type-Options"] = "nosniff"
                headers["Referrer-Policy"] = "no-referrer"
                headers["X-Frame-Options"] = "DENY"
                headers["Permissions-Policy"] = (
                    "camera=(), microphone=(), geolocation=()"
                )
                headers["Content-Security-Policy"] = (
                    DOCS_CSP if scope.get("path") in DOCS_PATHS else STRICT_API_CSP
                )
            await send(message)

        observer = getattr(getattr(scope.get("app"), "state", None), "observability", None)
        context = (
            observer.tracer.start_as_current_span(
                "http.request", record_exception=False, set_status_on_exception=False
            )
            if observer and scope["path"] != "/metrics"
            else nullcontext()
        )
        with context as span:
            try:
                await self.app(scope, receive, send_with_context)
            finally:
                route = getattr(scope.get("route"), "path", "unmatched")
                elapsed = perf_counter() - started
                method = (
                    scope["method"]
                    if scope["method"]
                    in {"GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"}
                    else "OTHER"
                )
                if observer and route != "/metrics":
                    observer.requests.labels(route, method, str(status_code)).inc()
                    observer.duration.labels(route, method).observe(elapsed)
                if span:
                    span.update_name(route)
                    span.set_attribute("http.response.status_code", status_code)
                    if status_code >= 500:
                        span.set_status(StatusCode.ERROR)
                logger.info(
                    "request.completed",
                    extra={
                        "request_id": request_id,
                        "method": method,
                        "route": route,
                        "status_code": status_code,
                        "duration_ms": round(elapsed * 1000, 2),
                    },
                )


class SafeErrorsMiddleware:
    """Inside CORS: unexpected errors receive the same origin policy as successes."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request_id = scope["state"]["request_id"]
        if scope["state"]["invalid_request_id"]:
            response = error_response(
                request_id,
                422,
                "validation_error",
                "Request validation failed.",
                [ErrorDetail(field="header.x-request-id", message="Expected a UUID.")],
            )
            await response(scope, receive, send)
            return
        response_started = False

        async def track_response(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, receive, track_response)
        except Exception as error:
            logger.error(
                "request.failed",
                extra={"request_id": request_id, "error_type": type(error).__name__},
            )
            if response_started:
                raise RuntimeError("Response failed after headers were sent") from None
            response = error_response(
                request_id, 500, "internal_error", "An unexpected error occurred."
            )
            await response(scope, receive, send)


class ApplicationCORSMiddleware(CORSMiddleware):
    """Keep Starlette origin checks and normalise rejected preflight responses."""

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            headers = Headers(scope=scope)
            if (
                scope["method"] == "OPTIONS"
                and "origin" in headers
                and "access-control-request-method" in headers
            ):
                response = self.preflight_response(headers)
                if response.status_code >= 400:
                    response = error_response(
                        scope["state"]["request_id"],
                        400,
                        "cors_not_allowed",
                        "The cross-origin request is not allowed.",
                        headers={
                            key: value
                            for key, value in response.headers.items()
                            if key not in {"content-length", "content-type"}
                        },
                    )
                await response(scope, receive, send)
                return
        await super().__call__(scope, receive, send)
