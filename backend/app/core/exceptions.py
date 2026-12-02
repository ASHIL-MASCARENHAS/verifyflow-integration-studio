"""Domain exceptions and centralized FastAPI error handlers."""
from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.logging import correlation_id_var

logger = logging.getLogger("verifyflow.errors")


class AppError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: Any = None,
        remediation: str | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details
        self.remediation = remediation


class AuthenticationError(AppError):
    def __init__(
        self,
        message: str = "Invalid or missing API key",
        code: str = "AUTHENTICATION_FAILED",
        remediation: str = "Provide a valid sandbox X-API-Key header.",
    ) -> None:
        super().__init__(
            code=code,
            message=message,
            status_code=status.HTTP_401_UNAUTHORIZED,
            remediation=remediation,
        )


class NotFoundError(AppError):
    def __init__(self, resource: str, identifier: str) -> None:
        super().__init__(
            code="RESOURCE_NOT_FOUND",
            message=f"{resource} '{identifier}' was not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            remediation=f"Verify the {resource.lower()} ID and ensure it belongs to the authenticated client.",
        )


class IdempotencyConflictError(AppError):
    def __init__(self, idempotency_key: str) -> None:
        super().__init__(
            code="IDEMPOTENCY_CONFLICT",
            message=f"Idempotency-Key '{idempotency_key}' was already used with a different request payload.",
            status_code=status.HTTP_409_CONFLICT,
            remediation="Generate a fresh Idempotency-Key for a new payload, or resend the exact original payload to replay.",
        )


class ValidationDomainError(AppError):
    def __init__(self, message: str, details: Any = None, remediation: str | None = None) -> None:
        super().__init__(
            code="VALIDATION_ERROR",
            message=message,
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            details=details,
            remediation=remediation or "Review the request schema and synthetic-only data rules.",
        )


def _error_body(
    code: str,
    message: str,
    details: Any = None,
    remediation: str | None = None,
) -> dict[str, Any]:
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details,
            "remediation": remediation,
            "correlation_id": correlation_id_var.get("-"),
        }
    }


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_body(
                code=exc.code,
                message=exc.message,
                details=exc.details,
                remediation=exc.remediation,
            ),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=_error_body(
                code="REQUEST_VALIDATION_FAILED",
                message="Request payload or headers failed schema validation.",
                details=jsonable_encoder(exc.errors()),
                remediation="Check required headers (X-API-Key, Idempotency-Key) and synthetic field constraints.",
            ),
        )

    @app.exception_handler(HTTPException)
    async def handle_http_exception(_request: Request, exc: HTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_body(
                code="HTTP_ERROR",
                message=str(exc.detail),
            ),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled exception: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_body(
                code="INTERNAL_SERVER_ERROR",
                message="An unexpected internal error occurred.",
                remediation="Inspect service logs with the correlation_id.",
            ),
        )
