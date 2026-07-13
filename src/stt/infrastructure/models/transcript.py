"""Transcription ORM model."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import Float, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from stt.core.enums.transcription import TranscriptionStatus
from stt.infrastructure.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Transcript(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Persisted speech-to-text output for a backend recording."""

    __tablename__ = "stt_transcripts"
    __table_args__ = (
        Index("ix_stt_transcripts_recording_id", "recording_id"),
        Index("ix_stt_transcripts_status", "status"),
        Index("ix_stt_transcripts_created_at", "created_at"),
    )

    recording_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(2048), nullable=False)
    language: Mapped[str | None] = mapped_column(String(16), nullable=True)
    transcript_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    detected_language_probability: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )
    processing_time_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    model_name: Mapped[str] = mapped_column(String(64), nullable=False)
    model_version: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=TranscriptionStatus.QUEUED.value,
    )
    segments_json: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONB,
        nullable=True,
    )
    error_message: Mapped[str | None] = mapped_column(String(512), nullable=True)
    call_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
