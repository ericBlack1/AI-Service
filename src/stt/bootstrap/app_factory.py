"""FastAPI application factory."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from stt import __version__
from stt.api.middleware.correlation_id import CorrelationIdMiddleware
from stt.api.router import api_router
from stt.bootstrap.lifespan import lifespan
from stt.core.config.settings import Settings, get_settings
from stt.core.exceptions.handlers import register_exception_handlers
from stt.transcription.whisper_engine import SpeechToTextEngine


def create_app(
    settings: Settings | None = None,
    *,
    transcription_engine: SpeechToTextEngine | None = None,
) -> FastAPI:
    """Build and configure the FastAPI application."""
    app_settings = settings or get_settings()
    show_docs = app_settings.app_env != "production" or app_settings.debug

    app = FastAPI(
        title=app_settings.app_name,
        version=__version__,
        debug=app_settings.debug,
        lifespan=lifespan,
        docs_url="/docs" if show_docs else None,
        redoc_url="/redoc" if show_docs else None,
        openapi_url="/openapi.json" if show_docs else None,
    )

    app.state.settings = app_settings
    app.state.transcription_engine_override = transcription_engine
    app.state.whisper_engine_loaded = True

    register_exception_handlers(app)
    _register_middleware(app, app_settings)
    app.include_router(api_router)

    return app


def _register_middleware(app: FastAPI, settings: Settings) -> None:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )
    app.add_middleware(CorrelationIdMiddleware)
