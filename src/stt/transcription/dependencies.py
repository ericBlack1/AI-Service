"""Transcription dependency injection."""

from typing import Annotated

from fastapi import Depends, Request

from stt.transcription.service import TranscriptionService


def get_transcription_service(request: Request) -> TranscriptionService:
    service: TranscriptionService | None = getattr(
        request.app.state,
        "transcription_service",
        None,
    )
    if service is None:
        msg = "Transcription service is not initialized"
        raise RuntimeError(msg)
    return service


TranscriptionServiceDep = Annotated[
    TranscriptionService,
    Depends(get_transcription_service),
]
