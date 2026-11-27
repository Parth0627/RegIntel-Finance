import logging
from typing import Any

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.envelope import error_response

logger = logging.getLogger("regintel.errors")


class AppError(Exception):
    """Base application exception with error code, status code, and optional details."""

    def __init__(
        self,
        message: str,
        code: str = "INTERNAL_ERROR",
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        details: Any = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details


# Backwards compatibility alias
AppException = AppError


class NotFoundError(AppError):
    def __init__(self, message: str, code: str = "RESOURCE_NOT_FOUND", details: Any = None) -> None:
        super().__init__(message, code=code, status_code=status.HTTP_404_NOT_FOUND, details=details)


class BadRequestError(AppError):
    def __init__(self, message: str, code: str = "BAD_REQUEST", details: Any = None) -> None:
        super().__init__(
            message, code=code, status_code=status.HTTP_400_BAD_REQUEST, details=details
        )


class ConflictError(AppError):
    def __init__(self, message: str, code: str = "CONFLICT", details: Any = None) -> None:
        super().__init__(message, code=code, status_code=status.HTTP_409_CONFLICT, details=details)


class ValidationError(AppError):
    def __init__(self, message: str, code: str = "VALIDATION_FAILED", details: Any = None) -> None:
        super().__init__(
            message,
            code=code,
            status_code=getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422),
            details=details,
        )


class ServiceUnavailableError(AppError):
    def __init__(
        self, message: str, code: str = "SERVICE_UNAVAILABLE", details: Any = None
    ) -> None:
        super().__init__(
            message,
            code=code,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            details=details,
        )


class UnauthorizedError(AppError):
    """401: not signed in, or the credentials or token are not valid."""

    def __init__(
        self, message: str = "Sign in required.", code: str = "UNAUTHORIZED", details: Any = None
    ) -> None:
        super().__init__(
            message, code=code, status_code=status.HTTP_401_UNAUTHORIZED, details=details
        )


class ForbiddenError(AppError):
    """403: signed in, but not allowed to do this."""

    def __init__(
        self,
        message: str = "You do not have access to this.",
        code: str = "FORBIDDEN",
        details: Any = None,
    ) -> None:
        super().__init__(message, code=code, status_code=status.HTTP_403_FORBIDDEN, details=details)


class TooManyRequestsError(AppError):
    """429: a rate limit was reached. details carries retry_after_seconds."""

    def __init__(
        self, retry_after: int, message: str = "Too many requests. Try again shortly."
    ) -> None:
        super().__init__(
            message,
            code="RATE_LIMITED",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            details={"retry_after_seconds": retry_after},
        )
        self.retry_after = retry_after


def register_exception_handlers(app: FastAPI) -> None:
    """Registers centralized exception handlers ensuring all errors return the shared envelope."""

    @app.exception_handler(AppException)
    async def app_exception_handler(_: Request, exc: AppException) -> JSONResponse:
        logger.warning(
            "Application exception: %s (code: %s, status: %d)",
            exc.message,
            exc.code,
            exc.status_code,
        )
        envelope = error_response(code=exc.code, message=exc.message, details=exc.details)
        headers = None
        if isinstance(exc, TooManyRequestsError):
            headers = {"Retry-After": str(exc.retry_after)}
        elif isinstance(exc, UnauthorizedError):
            headers = {"WWW-Authenticate": "Bearer"}
        return JSONResponse(
            status_code=exc.status_code, content=envelope.model_dump(), headers=headers
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
        logger.warning("Request validation failed: %s", exc.errors())
        envelope = error_response(
            code="REQUEST_VALIDATION_ERROR",
            message="Request input validation failed",
            details=exc.errors(),
        )
        return JSONResponse(
            status_code=getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422),
            content=envelope.model_dump(),
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(_: Request, exc: HTTPException) -> JSONResponse:
        logger.warning("HTTP exception: %s (status: %d)", exc.detail, exc.status_code)
        code = "HTTP_ERROR"
        if exc.status_code == 404:
            code = "RESOURCE_NOT_FOUND"
        elif exc.status_code == 401:
            code = "UNAUTHORIZED"
        elif exc.status_code == 403:
            code = "FORBIDDEN"
        envelope = error_response(code=code, message=str(exc.detail))
        return JSONResponse(status_code=exc.status_code, content=envelope.model_dump())

    @app.exception_handler(Exception)
    async def generic_exception_handler(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled server exception: %s", str(exc))
        envelope = error_response(
            code="UNHANDLED_SERVER_ERROR",
            message="An unexpected internal server error occurred.",
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=envelope.model_dump(),
        )
