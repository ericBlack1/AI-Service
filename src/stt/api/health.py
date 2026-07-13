"""Health endpoints."""

from typing import Any

from fastapi import APIRouter, Request, status
from fastapi.responses import JSONResponse

from stt import __version__
from stt.core.exceptions.handlers import _success
from stt.infrastructure.database.session import check_database_connection

router = APIRouter(tags=["health"])


@router.get("/health")
async def liveness(request: Request) -> dict[str, Any]:
    """Return process liveness without checking external dependencies."""
    return _success(
        request,
        {
            "status": "ok",
            "version": __version__,
            "service": "speech-to-text",
        },
    )


@router.get("/health/ready")
async def readiness(request: Request) -> JSONResponse:
    """Return readiness after verifying PostgreSQL and model availability."""
    checks: dict[str, str] = {
        "database": "unknown",
        "whisper_model": "unknown",
    }
    is_ready = True

    try:
        await check_database_connection()
        checks["database"] = "ok"
    except Exception:
        checks["database"] = "error"
        is_ready = False

    engine_loaded = getattr(request.app.state, "whisper_engine_loaded", False)
    checks["whisper_model"] = "ok" if engine_loaded else "error"
    if not engine_loaded:
        is_ready = False

    payload = _success(
        request,
        {
            "status": "ready" if is_ready else "not_ready",
            "checks": checks,
            "version": __version__,
        },
    )
    status_code = (
        status.HTTP_200_OK if is_ready else status.HTTP_503_SERVICE_UNAVAILABLE
    )
    return JSONResponse(status_code=status_code, content=payload)
