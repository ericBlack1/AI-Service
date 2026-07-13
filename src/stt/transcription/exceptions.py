"""Transcription domain exceptions."""

from stt.core.exceptions.base import NotFoundError, ProcessingError, ValidationError


class TranscriptionNotFoundError(NotFoundError):
    def __init__(self, message: str = "Transcription not found") -> None:
        super().__init__(message, code="TRANSCRIPTION_NOT_FOUND")


class AudioValidationError(ValidationError):
    def __init__(self, message: str, *, code: str = "INVALID_AUDIO") -> None:
        super().__init__(message, code=code)


class TranscriptionProcessingError(ProcessingError):
    def __init__(self, message: str, *, code: str = "TRANSCRIPTION_FAILED") -> None:
        super().__init__(message, code=code)


class RecordingNotFoundError(NotFoundError):
    def __init__(self, message: str = "Recording file not found") -> None:
        super().__init__(message, code="RECORDING_NOT_FOUND")
