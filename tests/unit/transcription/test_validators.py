"""Validator unit tests."""

import pytest

from stt.transcription.exceptions import AudioValidationError
from stt.transcription.validators import validate_declared_format


def test_validate_declared_format_accepts_supported() -> None:
    validate_declared_format("wav")
    validate_declared_format("MP3")


def test_validate_declared_format_rejects_unsupported() -> None:
    with pytest.raises(AudioValidationError, match="Unsupported audio format"):
        validate_declared_format("flac")


def test_validate_declared_format_allows_none() -> None:
    validate_declared_format(None)
