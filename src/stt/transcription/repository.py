"""Transcription persistence."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from stt.core.enums.transcription import TranscriptionStatus
from stt.infrastructure.models.transcript import Transcript


class TranscriptionRepository:
    """Data access for transcript records."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, transcription_id: uuid.UUID) -> Transcript | None:
        stmt = select(Transcript).where(Transcript.id == transcription_id)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_recording_id(self, recording_id: uuid.UUID) -> Transcript | None:
        stmt = (
            select(Transcript)
            .where(Transcript.recording_id == recording_id)
            .order_by(Transcript.created_at.desc())
            .limit(1)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def create_queued(
        self,
        *,
        recording_id: uuid.UUID,
        storage_path: str,
        call_id: uuid.UUID | None,
        model_name: str,
        model_version: str,
    ) -> Transcript:
        record = Transcript(
            recording_id=recording_id,
            storage_path=storage_path,
            call_id=call_id,
            model_name=model_name,
            model_version=model_version,
            status=TranscriptionStatus.QUEUED.value,
        )
        self._session.add(record)
        await self._session.flush()
        return record

    async def mark_processing(self, record: Transcript) -> None:
        record.status = TranscriptionStatus.PROCESSING.value
        await self._session.flush()

    async def mark_completed(
        self,
        record: Transcript,
        *,
        language: str,
        transcript_text: str,
        language_probability: float,
        processing_time_ms: int,
        segments_json: list[dict[str, object]] | None,
    ) -> None:
        record.language = language
        record.transcript_text = transcript_text
        record.detected_language_probability = language_probability
        record.processing_time_ms = processing_time_ms
        record.segments_json = segments_json
        record.status = TranscriptionStatus.COMPLETED.value
        record.error_message = None
        await self._session.flush()

    async def mark_failed(self, record: Transcript, *, error_message: str) -> None:
        record.status = TranscriptionStatus.FAILED.value
        record.error_message = error_message[:512]
        await self._session.flush()
