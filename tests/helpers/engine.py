"""Test doubles for speech-to-text engines."""

from __future__ import annotations

from pathlib import Path

from stt.transcription.whisper_engine import (
    SpeechToTextEngine,
    TranscriptionEngineResult,
    TranscriptSegmentResult,
)


class FakeSpeechToTextEngine(SpeechToTextEngine):
    """Deterministic engine for integration tests."""

    def __init__(
        self,
        *,
        transcript_text: str = "Hello, this is a test transcript.",
        language: str = "en",
        language_probability: float = 0.98,
        should_fail: bool = False,
        failure_message: str = "Model inference failed",
    ) -> None:
        self.transcript_text = transcript_text
        self.language = language
        self.language_probability = language_probability
        self.should_fail = should_fail
        self.failure_message = failure_message
        self.calls: list[Path] = []

    def transcribe(self, audio_path: Path) -> TranscriptionEngineResult:
        self.calls.append(audio_path)
        if self.should_fail:
            msg = self.failure_message
            raise RuntimeError(msg)

        return TranscriptionEngineResult(
            transcript_text=self.transcript_text,
            language=self.language,
            language_probability=self.language_probability,
            segments=[
                TranscriptSegmentResult(
                    start=0.0,
                    end=1.5,
                    text=self.transcript_text,
                    confidence=0.95,
                )
            ],
            processing_time_ms=120,
            model_name="fake-whisper-base",
            model_version="test",
        )
