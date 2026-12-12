"""Stable, public error contracts without reflecting untrusted input."""

from collections.abc import Mapping
from typing import Any

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse


class ErrorDetail(BaseModel):
    field: str
    message: str


class ErrorBody(BaseModel):
    code: str
    message: str
    request_id: str
    details: list[ErrorDetail] = Field(default_factory=list)


class ErrorResponse(BaseModel):
    error: ErrorBody


class ApplicationError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 503) -> None:
        self.code = code
        self.public_message = message
        self.status_code = status_code


def error_response(
    request_id: str,
    status_code: int,
    code: str,
    message: str,
    details: list[ErrorDetail] | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    body = ErrorResponse(
        error=ErrorBody(code=code, message=message, request_id=request_id, details=details or [])
    )
    return JSONResponse(
        status_code=status_code,
        content=body.model_dump(),
        headers={**(headers or {}), "Cache-Control": "no-store"},
    )


async def application_error_handler(request: Request, error: ApplicationError) -> JSONResponse:
    return error_response(
        request.state.request_id, error.status_code, error.code, error.public_message
    )


async def validation_error_handler(request: Request, error: RequestValidationError) -> JSONResponse:
    # Locations can contain caller-controlled keys, so allow only known contract fields.
    details = []
    for item in error.errors()[:20]:
        location = item.get("loc", ())
        field = (
            str(location[0])
            if location and location[0] in {"query", "body", "header", "path"}
            else "request"
        )
        details.append(ErrorDetail(field=field, message="Invalid or unexpected value."))
    return error_response(
        request.state.request_id, 422, "validation_error", "Request validation failed.", details
    )


async def http_error_handler(request: Request, error: HTTPException) -> JSONResponse:
    messages = {
        400: ("bad_request", "The request could not be processed."),
        401: ("unauthenticated", "Authentication is required."),
        403: ("forbidden", "This operation is not permitted."),
        404: ("not_found", "The requested resource was not found."),
        405: ("method_not_allowed", "This HTTP method is not allowed."),
        429: ("rate_limited", "Too many requests. Try again later."),
    }
    code, message = messages.get(error.status_code, ("http_error", "The request failed."))
    return error_response(
        request.state.request_id, error.status_code, code, message, headers=error.headers
    )


ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    status: {"model": ErrorResponse, "description": description}
    for status, description in {
        422: "Invalid request",
        503: "Application not ready",
        500: "Unexpected application failure",
    }.items()
}
