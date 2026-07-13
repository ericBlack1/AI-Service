"""Application exception types."""

from typing import Any


class AppException(Exception):
    """Base predictable application error."""

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code or self.__class__.__name__
        self.details = details or {}


class ValidationError(AppException):
    """Input or audio validation failure."""


class NotFoundError(AppException):
    """Missing resource."""


class ProcessingError(AppException):
    """Transcription pipeline failure."""
