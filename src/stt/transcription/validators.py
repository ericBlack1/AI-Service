"""Input validation helpers."""

from stt.transcription.constants import ALLOWED_AUDIO_FORMATS
from stt.transcription.exceptions import AudioValidationError


def validate_declared_format(audio_format: str | None) -> None:
    if audio_format is None:
        return
    if audio_format.lower() not in ALLOWED_AUDIO_FORMATS:
        raise AudioValidationError(
            f"Unsupported audio format: {audio_format}",
            code="UNSUPPORTED_FORMAT",
        )
