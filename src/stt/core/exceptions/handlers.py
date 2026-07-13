"""FastAPI exception handlers."""

import logging
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from stt.core.exceptions.base import AppException

logger = logging.getLogger(__name__)


def _envelope(
    *,
    request: Request,
    code: str,
    message: str,
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "success": False,
        "data": None,
        "error": {
            "code": code,
            "message": message,
            "details": details or {},
        },
        "meta": {"request_id": getattr(request.state, "request_id", None)},
    }


def _success(request: Request, data: Any) -> dict[str, Any]:
    return {
        "success": True,
        "data": data,
        "error": None,
        "meta": {"request_id": getattr(request.state, "request_id", None)},
    }


async def app_exception_handler(
    request: Request,
    exc: AppException,
) -> JSONResponse:
    status_code = _status_for(exc)
    logger.warning(
        "Application error",
        extra={"code": exc.code, "path": request.url.path},
    )
    return JSONResponse(
        status_code=status_code,
        content=_envelope(
            request=request,
            code=exc.code,
            message=exc.message,
            details=exc.details,
        ),
    )


async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content=_envelope(
            request=request,
            code="VALIDATION_ERROR",
            message="Request validation failed",
            details={"errors": exc.errors()},
        ),
    )


async def http_exception_handler(
    request: Request,
    exc: StarletteHTTPException,
) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content=_envelope(
            request=request,
            code="HTTP_ERROR",
            message=str(exc.detail),
        ),
    )


def _status_for(exc: AppException) -> int:
    from stt.core.exceptions.base import NotFoundError, ProcessingError, ValidationError

    if isinstance(exc, ValidationError):
        return status.HTTP_422_UNPROCESSABLE_CONTENT
    if isinstance(exc, NotFoundError):
        return status.HTTP_404_NOT_FOUND
    if isinstance(exc, ProcessingError):
        return status.HTTP_502_BAD_GATEWAY
    return status.HTTP_400_BAD_REQUEST


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppException, app_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(
        RequestValidationError,
        validation_exception_handler,  # type: ignore[arg-type]
    )
    app.add_exception_handler(
        StarletteHTTPException,
        http_exception_handler,  # type: ignore[arg-type]
    )
