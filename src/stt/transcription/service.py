"""Transcription orchestration service."""

from __future__ import annotations

import asyncio
import logging
import uuid
from collections.abc import Coroutine
from pathlib import Path
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from stt.core.config.settings import Settings
from stt.core.enums.transcription import TranscriptionStatus
from stt.infrastructure.backend_client import (
    build_completion_payload,
    notify_backend,
)
from stt.transcription.audio import resolve_recording_path, validate_audio_file
from stt.transcription.constants import WHISPER_MODEL_VERSION
from stt.transcription.exceptions import (
    TranscriptionNotFoundError,
    TranscriptionProcessingError,
)
from stt.transcription.repository import TranscriptionRepository
from stt.transcription.schemas import (
    ProcessTranscriptionRequest,
    ProcessTranscriptionResponse,
    TranscriptionResponse,
)
from stt.transcription.whisper_engine import SpeechToTextEngine

logger = logging.getLogger(__name__)


class TranscriptionService:
    """Coordinates validation, Whisper transcription, persistence, and callbacks."""

    def __init__(
        self,
        *,
        settings: Settings,
        session_factory: async_sessionmaker[AsyncSession],
        engine: SpeechToTextEngine,
        job_semaphore: asyncio.Semaphore,
    ) -> None:
        self._settings = settings
        self._session_factory = session_factory
        self._engine = engine
        self._job_semaphore = job_semaphore
        self._background_tasks: set[asyncio.Task[None]] = set()

    def _schedule_job(self, coro: Coroutine[Any, Any, None]) -> None:
        task: asyncio.Task[None] = asyncio.create_task(coro)
        self._background_tasks.add(task)
        task.add_done_callback(self._background_tasks.discard)

    async def queue_transcription(
        self,
        request: ProcessTranscriptionRequest,
    ) -> ProcessTranscriptionResponse:
        """Validate request and enqueue background transcription."""
        audio_path = resolve_recording_path(self._settings, request.storage_path)
        validate_audio_file(audio_path, audio_format=request.audio_format)

        async with self._session_factory() as session:
            repo = TranscriptionRepository(session)
            existing = await repo.get_by_recording_id(request.recording_id)
            if existing is not None and existing.status in {
                TranscriptionStatus.QUEUED.value,
                TranscriptionStatus.PROCESSING.value,
                TranscriptionStatus.COMPLETED.value,
            }:
                return ProcessTranscriptionResponse(
                    transcription_id=existing.id,
                    recording_id=existing.recording_id,
                    status=existing.status,
                )

            record = await repo.create_queued(
                recording_id=request.recording_id,
                storage_path=request.storage_path,
                call_id=request.call_id,
                model_name=f"whisper-{self._settings.whisper_model_size}",
                model_version=WHISPER_MODEL_VERSION,
            )
            await session.commit()
            transcription_id = record.id

        logger.info(
            "Transcription job queued",
            extra={
                "transcription_id": str(transcription_id),
                "recording_id": str(request.recording_id),
            },
        )

        self._schedule_job(
            self._run_job(
                transcription_id=transcription_id,
                audio_path=audio_path,
                callback_url=request.callback_url,
            )
        )

        return ProcessTranscriptionResponse(
            transcription_id=transcription_id,
            recording_id=request.recording_id,
            status=TranscriptionStatus.QUEUED.value,
        )

    async def get_transcription(
        self,
        transcription_id: uuid.UUID,
    ) -> TranscriptionResponse:
        async with self._session_factory() as session:
            repo = TranscriptionRepository(session)
            record = await repo.get_by_id(transcription_id)
            if record is None:
                raise TranscriptionNotFoundError()
            return TranscriptionResponse.from_orm_record(record)

    async def _run_job(
        self,
        *,
        transcription_id: uuid.UUID,
        audio_path: Path,
        callback_url: str | None,
    ) -> None:
        async with self._job_semaphore:
            try:
                timeout = self._settings.transcription_timeout_seconds
                async with asyncio.timeout(timeout):
                    await self._process(transcription_id, audio_path, callback_url)
            except TimeoutError:
                await self._fail_job(
                    transcription_id,
                    "Transcription timed out",
                    callback_url,
                )
            except Exception as exc:
                logger.exception(
                    "Transcription job failed",
                    extra={"transcription_id": str(transcription_id)},
                )
                await self._fail_job(transcription_id, str(exc), callback_url)

    async def _process(
        self,
        transcription_id: uuid.UUID,
        audio_path: Path,
        callback_url: str | None,
    ) -> None:
        async with self._session_factory() as session:
            repo = TranscriptionRepository(session)
            record = await repo.get_by_id(transcription_id)
            if record is None:
                return
            await repo.mark_processing(record)
            await session.commit()

        logger.info(
            "Audio loaded for transcription",
            extra={"transcription_id": str(transcription_id), "path": str(audio_path)},
        )

        try:
            result = await asyncio.to_thread(self._engine.transcribe, audio_path)
        except Exception as exc:
            raise TranscriptionProcessingError(str(exc)) from exc

        logger.info(
            "Language detected",
            extra={
                "transcription_id": str(transcription_id),
                "language": result.language,
                "probability": result.language_probability,
            },
        )

        segments_json: list[dict[str, object]] = [
            {
                "start": segment.start,
                "end": segment.end,
                "text": segment.text,
                "confidence": segment.confidence,
            }
            for segment in result.segments
        ]

        async with self._session_factory() as session:
            repo = TranscriptionRepository(session)
            record = await repo.get_by_id(transcription_id)
            if record is None:
                return
            await repo.mark_completed(
                record,
                language=result.language,
                transcript_text=result.transcript_text,
                language_probability=result.language_probability,
                processing_time_ms=result.processing_time_ms,
                segments_json=segments_json,
            )
            await session.commit()

            payload = build_completion_payload(
                transcription_id=record.id,
                recording_id=record.recording_id,
                call_id=record.call_id,
                status=TranscriptionStatus.COMPLETED.value,
                language=record.language,
                transcript_text=record.transcript_text,
                processing_time_ms=record.processing_time_ms,
            )

        await notify_backend(self._settings, callback_url=callback_url, payload=payload)

    async def _fail_job(
        self,
        transcription_id: uuid.UUID,
        message: str,
        callback_url: str | None,
    ) -> None:
        async with self._session_factory() as session:
            repo = TranscriptionRepository(session)
            record = await repo.get_by_id(transcription_id)
            if record is None:
                return
            await repo.mark_failed(record, error_message=message)
            await session.commit()
            payload = build_completion_payload(
                transcription_id=record.id,
                recording_id=record.recording_id,
                call_id=record.call_id,
                status=TranscriptionStatus.FAILED.value,
                language=record.language,
                transcript_text=record.transcript_text,
                processing_time_ms=record.processing_time_ms,
            )
        await notify_backend(self._settings, callback_url=callback_url, payload=payload)
