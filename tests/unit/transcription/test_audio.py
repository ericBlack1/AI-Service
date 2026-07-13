"""Audio validation unit tests."""

from pathlib import Path

import pytest

from stt.core.config.settings import Settings
from stt.transcription.audio import resolve_recording_path, validate_audio_file
from stt.transcription.exceptions import AudioValidationError, RecordingNotFoundError
from tests.helpers.audio import create_silent_wav


def test_validate_wav_success(tmp_path: Path) -> None:
    audio_path = tmp_path / "sample.wav"
    create_silent_wav(audio_path)

    detected = validate_audio_file(audio_path, audio_format="wav")

    assert detected == "wav"


def test_validate_empty_file(tmp_path: Path) -> None:
    audio_path = tmp_path / "empty.wav"
    audio_path.write_bytes(b"")

    with pytest.raises(AudioValidationError, match="Empty audio file"):
        validate_audio_file(audio_path)


def test_validate_unsupported_extension(tmp_path: Path) -> None:
    audio_path = tmp_path / "sample.flac"
    audio_path.write_bytes(b"not-really-flac")

    with pytest.raises(AudioValidationError, match="Unsupported audio extension"):
        validate_audio_file(audio_path)


def test_validate_format_mismatch(tmp_path: Path) -> None:
    audio_path = tmp_path / "sample.wav"
    create_silent_wav(audio_path)

    with pytest.raises(AudioValidationError, match="does not match"):
        validate_audio_file(audio_path, audio_format="mp3")


def test_resolve_recording_path_success(settings_with_storage: Settings) -> None:
    root = settings_with_storage.recording_storage_dir
    relative = "calls/test.wav"
    target = root / relative
    create_silent_wav(target)

    resolved = resolve_recording_path(settings_with_storage, relative)

    assert resolved == target.resolve()


def test_resolve_recording_missing(settings_with_storage: Settings) -> None:
    with pytest.raises(RecordingNotFoundError):
        resolve_recording_path(settings_with_storage, "missing/file.wav")


def test_resolve_recording_path_traversal(settings_with_storage: Settings) -> None:
    with pytest.raises(AudioValidationError, match="Invalid storage path"):
        resolve_recording_path(settings_with_storage, "../secret.wav")
