"""Speech-to-text engine abstractions."""

from __future__ import annotations

import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class TranscriptSegmentResult:
    start: float
    end: float
    text: str
    confidence: float | None


@dataclass(frozen=True, slots=True)
class TranscriptionEngineResult:
    transcript_text: str
    language: str
    language_probability: float
    segments: list[TranscriptSegmentResult]
    processing_time_ms: int
    model_name: str
    model_version: str


class SpeechToTextEngine(ABC):
    """Engine-agnostic transcription interface."""

    @abstractmethod
    def transcribe(self, audio_path: Path) -> TranscriptionEngineResult:
        """Transcribe an audio file on disk."""


class FasterWhisperEngine(SpeechToTextEngine):
    """Faster-Whisper implementation backed by CTranslate2."""

    def __init__(
        self,
        *,
        model_size: str,
        device: str,
        compute_type: str,
        model_version: str,
    ) -> None:
        from faster_whisper import WhisperModel

        logger.info(
            "Loading Faster-Whisper model",
            extra={
                "model_size": model_size,
                "device": device,
                "compute_type": compute_type,
            },
        )
        self._model = WhisperModel(
            model_size,
            device=device,
            compute_type=compute_type,
        )
        self._model_size = model_size
        self._model_version = model_version
        logger.info("Faster-Whisper model ready")

    def transcribe(self, audio_path: Path) -> TranscriptionEngineResult:
        start = time.perf_counter()
        segments_iter, info = self._model.transcribe(
            str(audio_path),
            beam_size=5,
            vad_filter=True,
        )

        segments: list[TranscriptSegmentResult] = []
        text_parts: list[str] = []
        for segment in segments_iter:
            confidence = None
            if segment.avg_logprob is not None:
                import math

                confidence = round(math.exp(segment.avg_logprob), 4)
            segments.append(
                TranscriptSegmentResult(
                    start=round(segment.start, 3),
                    end=round(segment.end, 3),
                    text=segment.text.strip(),
                    confidence=confidence,
                )
            )
            if segment.text.strip():
                text_parts.append(segment.text.strip())

        elapsed_ms = int((time.perf_counter() - start) * 1000)
        language_probability = float(info.language_probability or 0.0)

        logger.info(
            "Transcription completed",
            extra={
                "language": info.language,
                "duration_ms": elapsed_ms,
                "segments": len(segments),
            },
        )

        return TranscriptionEngineResult(
            transcript_text=" ".join(text_parts).strip(),
            language=info.language,
            language_probability=round(language_probability, 4),
            segments=segments,
            processing_time_ms=elapsed_ms,
            model_name=f"faster-whisper-{self._model_size}",
            model_version=self._model_version,
        )


def create_speech_engine(
    *,
    engine_name: str,
    model_size: str,
    device: str,
    compute_type: str,
    model_version: str,
) -> SpeechToTextEngine:
    """Build the configured speech-to-text engine."""
    if engine_name == "openai-whisper":
        return OpenAIWhisperEngine(model_size=model_size, model_version=model_version)
    return FasterWhisperEngine(
        model_size=model_size,
        device=device,
        compute_type=compute_type,
        model_version=model_version,
    )


class OpenAIWhisperEngine(SpeechToTextEngine):
    """Fallback engine using openai-whisper when configured."""

    def __init__(self, *, model_size: str, model_version: str) -> None:
        import whisper

        logger.info("Loading OpenAI Whisper model", extra={"model_size": model_size})
        self._model = whisper.load_model(model_size)
        self._model_size = model_size
        self._model_version = model_version

    def transcribe(self, audio_path: Path) -> TranscriptionEngineResult:
        start = time.perf_counter()
        result = self._model.transcribe(str(audio_path))
        elapsed_ms = int((time.perf_counter() - start) * 1000)

        segments = [
            TranscriptSegmentResult(
                start=round(float(item["start"]), 3),
                end=round(float(item["end"]), 3),
                text=str(item["text"]).strip(),
                confidence=None,
            )
            for item in result.get("segments", [])
        ]
        language = str(result.get("language", "unknown"))

        return TranscriptionEngineResult(
            transcript_text=str(result.get("text", "")).strip(),
            language=language,
            language_probability=0.0,
            segments=segments,
            processing_time_ms=elapsed_ms,
            model_name=f"openai-whisper-{self._model_size}",
            model_version=self._model_version,
        )
