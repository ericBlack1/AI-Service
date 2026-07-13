"""Pydantic schemas for transcription API."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class TranscriptSegment(BaseModel):
    """A timestamped portion of a transcript."""

    start: float
    end: float
    text: str
    confidence: float | None = None


class ProcessTranscriptionRequest(BaseModel):
    """Request to transcribe a backend recording."""

    recording_id: uuid.UUID
    storage_path: str = Field(
        description="Relative path under the shared recording storage root",
    )
    call_id: uuid.UUID | None = None
    audio_format: str | None = None
    callback_url: str | None = Field(
        default=None,
        description="Override backend webhook URL for this job",
    )


class ProcessTranscriptionResponse(BaseModel):
    """Acknowledgement that a transcription job was queued."""

    transcription_id: uuid.UUID
    recording_id: uuid.UUID
    status: str


class TranscriptionResponse(BaseModel):
    """Full transcription details."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    recording_id: uuid.UUID
    call_id: uuid.UUID | None
    storage_path: str
    language: str | None
    transcript_text: str | None
    detected_language_probability: float | None
    processing_time_ms: int | None
    model_name: str
    model_version: str
    status: str
    segments: list[TranscriptSegment] | None = None
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_orm_record(
        cls,
        record: Any,
    ) -> TranscriptionResponse:
        segments = None
        if record.segments_json:
            segments = [
                TranscriptSegment.model_validate(item)
                for item in record.segments_json
            ]
        return cls(
            id=record.id,
            recording_id=record.recording_id,
            call_id=record.call_id,
            storage_path=record.storage_path,
            language=record.language,
            transcript_text=record.transcript_text,
            detected_language_probability=record.detected_language_probability,
            processing_time_ms=record.processing_time_ms,
            model_name=record.model_name,
            model_version=record.model_version,
            status=record.status,
            segments=segments,
            error_message=record.error_message,
            created_at=record.created_at,
            updated_at=record.updated_at,
        )
