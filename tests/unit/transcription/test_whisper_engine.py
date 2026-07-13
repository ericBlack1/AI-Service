"""Whisper engine unit tests."""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from stt.transcription.whisper_engine import (
    FasterWhisperEngine,
    create_speech_engine,
)
from tests.helpers.audio import create_silent_wav


def test_create_speech_engine_defaults_to_faster_whisper() -> None:
    with patch("stt.transcription.whisper_engine.FasterWhisperEngine") as mock_cls:
        mock_cls.return_value = MagicMock()
        create_speech_engine(
            engine_name="faster-whisper",
            model_size="tiny",
            device="cpu",
            compute_type="int8",
            model_version="test",
        )
        mock_cls.assert_called_once()


def test_faster_whisper_transcribe(tmp_path: Path) -> None:
    audio_path = tmp_path / "clip.wav"
    create_silent_wav(audio_path)

    segment = MagicMock()
    segment.start = 0.0
    segment.end = 1.2
    segment.text = " test phrase "
    segment.avg_logprob = -0.1

    info = MagicMock()
    info.language = "en"
    info.language_probability = 0.91

    model = MagicMock()
    model.transcribe.return_value = ([segment], info)

    with patch("faster_whisper.WhisperModel", return_value=model):
        engine = FasterWhisperEngine(
            model_size="tiny",
            device="cpu",
            compute_type="int8",
            model_version="test",
        )
        result = engine.transcribe(audio_path)

    assert result.transcript_text == "test phrase"
    assert result.language == "en"
    assert result.language_probability == pytest.approx(0.91)
    assert len(result.segments) == 1
    assert result.segments[0].confidence is not None
