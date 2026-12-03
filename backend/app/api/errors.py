"""Centralized API error envelope and exception handlers."""

from typing import Any

from app.domain.errors import DomainError
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


def error_payload(
    code: str, message: str, details: dict[str, Any] | list[Any] | None = None
) -> dict[str, Any]:
    """Build standard error envelope."""
    return {"error": {"code": code, "message": message, "details": details or {}}}


async def _domain_error_handler(_request: Request, exc: Exception) -> JSONResponse:
    err = exc if isinstance(exc, DomainError) else DomainError(str(exc))
    return JSONResponse(
        status_code=err.http_status,
        content=error_payload(err.code, err.message, err.details),
    )


async def _http_error_handler(_request: Request, exc: Exception) -> JSONResponse:
    err = exc if isinstance(exc, StarletteHTTPException) else StarletteHTTPException(500)
    return JSONResponse(
        status_code=err.status_code,
        content=error_payload(f"HTTP_{err.status_code}", str(err.detail)),
    )


async def _validation_error_handler(_request: Request, exc: Exception) -> JSONResponse:
    details = exc.errors() if isinstance(exc, RequestValidationError) else []
    return JSONResponse(
        status_code=422,
        content=error_payload("REQUEST_VALIDATION_ERROR", "Invalid request payload", list(details)),
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Register global exception handlers on the FastAPI app."""
    app.add_exception_handler(DomainError, _domain_error_handler)
    app.add_exception_handler(StarletteHTTPException, _http_error_handler)
    app.add_exception_handler(RequestValidationError, _validation_error_handler)
