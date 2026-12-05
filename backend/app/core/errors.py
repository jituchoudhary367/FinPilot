"""Centralized exceptions and FastAPI error handlers."""

import logging
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.schemas.common import ErrorBody, ErrorItem, ErrorResponse

logger = logging.getLogger(__name__)


class AppException(Exception):
    """Base application exception carrying HTTP status and structured error details."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        code: str = "application_error",
        details: list[ErrorItem] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
        self.details = details or []


def _get_request_id(request: Request) -> str | None:
    """Extract request_id from request state if available."""
    return getattr(request.state, "request_id", None)


def _build_error_response(
    *,
    status_code: int,
    code: str,
    message: str,
    request: Request,
    details: list[ErrorItem] | None = None,
) -> JSONResponse:
    """Create a consistent JSON error response."""
    payload = ErrorResponse(
        error=ErrorBody(
            code=code,
            message=message,
            details=details or [],
        ),
        request_id=_get_request_id(request),
    )
    return JSONResponse(status_code=status_code, content=payload.model_dump(mode="json"))


def register_exception_handlers(app: FastAPI) -> None:
    """Attach centralized exception handlers to the FastAPI application."""

    @app.exception_handler(AppException)
    async def handle_app_exception(request: Request, exc: AppException) -> JSONResponse:
        logger.warning(
            "Application error",
            extra={
                "code": exc.code,
                "status_code": exc.status_code,
                "path": request.url.path,
                "request_id": _get_request_id(request),
            },
        )
        return _build_error_response(
            status_code=exc.status_code,
            code=exc.code,
            message=exc.message,
            request=request,
            details=exc.details,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        items: list[ErrorItem] = []
        for err in exc.errors():
            loc = ".".join(str(part) for part in err.get("loc", ()))
            items.append(
                ErrorItem(
                    field=loc or None,
                    message=str(err.get("msg", "Invalid value")),
                    type=str(err.get("type", "validation_error")),
                )
            )
        return _build_error_response(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="validation_error",
            message="Request validation failed",
            request=request,
            details=items,
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        detail: Any = exc.detail
        message = detail if isinstance(detail, str) else "HTTP error"
        return _build_error_response(
            status_code=exc.status_code,
            code=f"http_{exc.status_code}",
            message=message,
            request=request,
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_exception(request: Request, exc: Exception) -> JSONResponse:
        logger.exception(
            "Unhandled server exception",
            extra={
                "path": request.url.path,
                "method": request.method,
                "request_id": _get_request_id(request),
            },
            exc_info=exc,
        )
        return _build_error_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            code="internal_server_error",
            message="An unexpected internal error occurred",
            request=request,
        )
