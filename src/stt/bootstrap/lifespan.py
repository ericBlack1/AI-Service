"""Application startup and shutdown lifecycle hooks."""

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from stt.core.config.settings import Settings, get_settings
from stt.core.logging.setup import setup_logging
from stt.infrastructure.database.session import close_db, get_session_factory, init_db
from stt.transcription.service import TranscriptionService
from stt.transcription.whisper_engine import SpeechToTextEngine, create_speech_engine

logger = logging.getLogger(__name__)


def _load_engine(settings: Settings) -> SpeechToTextEngine:
    from stt.transcription.constants import WHISPER_MODEL_VERSION

    return create_speech_engine(
        engine_name=settings.whisper_engine,
        model_size=settings.whisper_model_size,
        device=settings.whisper_device,
        compute_type=settings.whisper_compute_type,
        model_version=WHISPER_MODEL_VERSION,
    )


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Initialize and tear down shared application resources."""
    settings: Settings = app.state.settings

    setup_logging(
        app_name=settings.app_name,
        log_level=settings.log_level,
        app_env=settings.app_env,
    )

    logger.info("Starting %s (%s)", settings.app_name, settings.app_env)

    init_db(database_url=settings.database_url, echo=settings.database_echo)

    override: SpeechToTextEngine | None = getattr(
        app.state,
        "transcription_engine_override",
        None,
    )
    if override is not None:
        engine = override
        logger.info("Using injected transcription engine")
    else:
        try:
            engine = await asyncio.to_thread(_load_engine, settings)
            app.state.whisper_engine_loaded = True
            logger.info("Whisper model initialized")
        except Exception:
            logger.exception("Failed to load Whisper model")
            app.state.whisper_engine_loaded = False
            raise

    job_semaphore = asyncio.Semaphore(settings.max_concurrent_jobs)
    app.state.transcription_service = TranscriptionService(
        settings=settings,
        session_factory=get_session_factory(),
        engine=engine,
        job_semaphore=job_semaphore,
    )

    logger.info("Application startup complete")

    try:
        yield
    finally:
        logger.info("Shutting down %s", settings.app_name)
        await close_db()
        get_settings.cache_clear()
        logger.info("Application shutdown complete")
