"""Test application bootstrap helpers."""

from __future__ import annotations

import asyncio

from fastapi import FastAPI
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from stt.core.config.settings import Settings
from stt.infrastructure.database import session as db_session_module
from stt.infrastructure.database.base import Base
from stt.infrastructure.models.transcript import Transcript
from stt.transcription.service import TranscriptionService
from stt.transcription.whisper_engine import SpeechToTextEngine


def attach_transcription_service(
    app: FastAPI,
    *,
    settings: Settings,
    engine: SpeechToTextEngine,
) -> None:
    """Initialize DB and transcription service without loading Whisper."""
    db_session_module.init_db(
        database_url=settings.database_url,
        echo=settings.database_echo,
    )
    app.state.transcription_service = TranscriptionService(
        settings=settings,
        session_factory=db_session_module.get_session_factory(),
        engine=engine,
        job_semaphore=asyncio.Semaphore(settings.max_concurrent_jobs),
    )
    app.state.whisper_engine_loaded = True


async def ensure_stt_schema(engine: AsyncEngine) -> None:
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)


async def cleanup_stt_transcripts(session_factory: async_sessionmaker) -> None:
    async with session_factory() as session:
        await session.execute(delete(Transcript))
        await session.commit()
