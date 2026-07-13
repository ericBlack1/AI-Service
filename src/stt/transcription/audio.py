"""Audio file validation and path resolution."""

from __future__ import annotations

import logging
import wave
from pathlib import Path

from stt.core.config.settings import Settings
from stt.transcription.constants import ALLOWED_AUDIO_EXTENSIONS, ALLOWED_AUDIO_FORMATS
from stt.transcription.exceptions import AudioValidationError, RecordingNotFoundError

logger = logging.getLogger(__name__)


def resolve_recording_path(settings: Settings, storage_path: str) -> Path:
    """Resolve a backend storage path safely within the recording root."""
    cleaned = storage_path.strip().lstrip("/")
    if ".." in cleaned.split("/"):
        raise AudioValidationError("Invalid storage path", code="PATH_TRAVERSAL")

    root = settings.recording_storage_dir
    candidate = (root / cleaned).resolve()
    if not str(candidate).startswith(str(root)):
        raise AudioValidationError("Invalid storage path", code="PATH_TRAVERSAL")
    if not candidate.is_file():
        raise RecordingNotFoundError(f"Recording not found at {cleaned}")
    return candidate


def validate_audio_file(path: Path, *, audio_format: str | None = None) -> str:
    """Validate audio file presence, size, and basic readability."""
    if not path.is_file():
        raise RecordingNotFoundError()

    size = path.stat().st_size
    if size == 0:
        raise AudioValidationError("Empty audio file", code="EMPTY_FILE")

    extension = path.suffix.lower()
    if extension not in ALLOWED_AUDIO_EXTENSIONS:
        raise AudioValidationError(
            f"Unsupported audio extension: {extension or 'none'}",
            code="UNSUPPORTED_FORMAT",
        )

    detected = extension.lstrip(".")
    if audio_format is not None and audio_format.lower() != detected:
        raise AudioValidationError(
            f"Declared format {audio_format} does not match file extension",
            code="FORMAT_MISMATCH",
        )

    if detected not in ALLOWED_AUDIO_FORMATS:
        raise AudioValidationError(
            f"Unsupported audio format: {detected}",
            code="UNSUPPORTED_FORMAT",
        )

    if detected == "wav":
        _validate_wav(path)

    logger.info(
        "Audio validated",
        extra={"path": str(path), "format": detected, "bytes": size},
    )
    return detected


def _validate_wav(path: Path) -> None:
    try:
        with path.open("rb") as handle, wave.open(handle, "rb") as wav_file:
            if wav_file.getnframes() == 0:
                raise AudioValidationError("Empty WAV audio", code="CORRUPT_AUDIO")
    except wave.Error as exc:
        raise AudioValidationError(
            "Corrupted or unreadable WAV file",
            code="CORRUPT_AUDIO",
        ) from exc
