"""Backend webhook client tests."""

from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from stt.core.config.settings import Settings
from stt.infrastructure.backend_client import notify_backend


@pytest.mark.asyncio
async def test_notify_backend_skips_when_url_unset() -> None:
    settings = Settings(backend_webhook_url=None)
    await notify_backend(settings, callback_url=None, payload={"recording_id": "1"})


@pytest.mark.asyncio
async def test_notify_backend_logs_warning_on_connection_error(caplog) -> None:
    settings = Settings(backend_webhook_url="http://localhost:59999/webhook")
    with patch("stt.infrastructure.backend_client.httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_client.post.side_effect = httpx.ConnectError("connection refused")
        mock_client_cls.return_value = mock_client

        await notify_backend(
            settings,
            callback_url=None,
            payload={"recording_id": "abc"},
        )

    assert "Backend webhook unreachable" in caplog.text
    assert "Traceback" not in caplog.text


@pytest.mark.asyncio
async def test_notify_backend_logs_warning_on_http_error(caplog) -> None:
    settings = Settings(backend_webhook_url="http://localhost:8000/webhook")
    response = MagicMock()
    response.status_code = 404
    response.raise_for_status.side_effect = httpx.HTTPStatusError(
        "not found",
        request=MagicMock(),
        response=response,
    )

    with patch("stt.infrastructure.backend_client.httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_client.post.return_value = response
        mock_client_cls.return_value = mock_client

        await notify_backend(
            settings,
            callback_url=None,
            payload={"recording_id": "abc"},
        )

    assert "Backend webhook returned 404" in caplog.text
