"""Transcription processing status."""

from enum import StrEnum


class TranscriptionStatus(StrEnum):
    """Lifecycle of a transcription job."""

    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
