"""Backend webhook notification client."""

from __future__ import annotations

import logging
import uuid
from typing import Any

import httpx

from stt.core.config.settings import Settings

logger = logging.getLogger(__name__)


async def notify_backend(
    settings: Settings,
    *,
    callback_url: str | None,
    payload: dict[str, Any],
) -> None:
    """Notify the main backend that transcription finished."""
    url = callback_url or settings.backend_webhook_url
    if not url:
        logger.info(
            "Skipping backend notification — no webhook URL configured",
            extra={"recording_id": payload.get("recording_id")},
        )
        return

    headers: dict[str, str] = {"Content-Type": "application/json"}
    if settings.backend_webhook_secret:
        headers["X-STT-Secret"] = settings.backend_webhook_secret

    recording_id = payload.get("recording_id")
    try:
        async with httpx.AsyncClient(
            timeout=settings.backend_webhook_timeout_seconds
        ) as client:
            response = await client.post(url, json=payload, headers=headers)
            response.raise_for_status()
        logger.info(
            "Backend notified of transcription completion",
            extra={
                "recording_id": recording_id,
                "transcription_id": payload.get("transcription_id"),
            },
        )
    except httpx.ConnectError:
        logger.warning(
            "Backend webhook unreachable — transcription still saved. "
            "Start the backend or clear BACKEND_WEBHOOK_URL for local-only dev.",
            extra={"recording_id": recording_id, "webhook_url": url},
        )
    except httpx.TimeoutException:
        logger.warning(
            "Backend webhook timed out — transcription still saved.",
            extra={"recording_id": recording_id, "webhook_url": url},
        )
    except httpx.HTTPStatusError as exc:
        logger.warning(
            "Backend webhook returned %s — transcription still saved.",
            exc.response.status_code,
            extra={"recording_id": recording_id, "webhook_url": url},
        )
    except Exception:
        logger.exception(
            "Unexpected error notifying backend",
            extra={"recording_id": recording_id},
        )


def build_completion_payload(
    *,
    transcription_id: uuid.UUID,
    recording_id: uuid.UUID,
    call_id: uuid.UUID | None,
    status: str,
    language: str | None,
    transcript_text: str | None,
    processing_time_ms: int | None,
) -> dict[str, Any]:
    preview = (transcript_text or "")[:240]
    return {
        "transcription_id": str(transcription_id),
        "recording_id": str(recording_id),
        "call_id": str(call_id) if call_id else None,
        "status": status,
        "language": language,
        "transcript_preview": preview,
        "transcript_text": transcript_text,
        "processing_time_ms": processing_time_ms,
    }
