"""Transcription HTTP routes."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, Depends, Request, UploadFile, status
from fastapi.exceptions import HTTPException

from stt.core.config.settings import Settings, get_settings
from stt.core.exceptions.handlers import _success
from stt.transcription.dependencies import TranscriptionServiceDep
from stt.transcription.schemas import ProcessTranscriptionRequest
from stt.transcription.validators import validate_declared_format

router = APIRouter(prefix="/transcriptions", tags=["transcriptions"])


@router.post(
    "/process",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Queue transcription for a recording",
)
async def process_transcription(
    request: Request,
    body: ProcessTranscriptionRequest,
    service: TranscriptionServiceDep,
) -> dict[str, Any]:
    """
    Start speech-to-text processing for a backend recording reference.

    Returns immediately with a queued job id while transcription runs
    asynchronously.
    """
    validate_declared_format(body.audio_format)
    result = await service.queue_transcription(body)
    return _success(request, result.model_dump(mode="json"))


@router.post(
    "/dev/upload",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Upload and transcribe audio (development only)",
    include_in_schema=True,
)
async def dev_upload_transcription(
    request: Request,
    file: UploadFile,
    service: TranscriptionServiceDep,
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Local development helper — saves an uploaded file and queues transcription."""
    if settings.app_env != "development":
        raise HTTPException(status_code=404, detail="Not found")

    suffix = Path(file.filename or "recording.wav").suffix.lower()
    recording_id = uuid4()
    relative_path = f"dev/{recording_id}{suffix}"
    destination = settings.recording_storage_dir / relative_path
    destination.parent.mkdir(parents=True, exist_ok=True)

    content = await file.read()
    destination.write_bytes(content)

    body = ProcessTranscriptionRequest(
        recording_id=recording_id,
        storage_path=relative_path,
        audio_format=suffix.lstrip(".") or None,
    )
    result = await service.queue_transcription(body)
    return _success(request, result.model_dump(mode="json"))


@router.get(
    "/{transcription_id}",
    summary="Get transcription details",
)
async def get_transcription(
    request: Request,
    transcription_id: uuid.UUID,
    service: TranscriptionServiceDep,
) -> dict[str, Any]:
    """Return transcript metadata, text, and optional timestamped segments."""
    result = await service.get_transcription(transcription_id)
    return _success(request, result.model_dump(mode="json"))
