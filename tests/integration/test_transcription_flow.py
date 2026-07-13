"""End-to-end transcription flow tests."""

from __future__ import annotations

import asyncio
import uuid
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import create_async_engine

from stt.bootstrap.app_factory import create_app
from stt.core.config.settings import Settings
from stt.core.enums.transcription import TranscriptionStatus
from stt.infrastructure.database import session as db_session_module
from tests.helpers.app import (
    attach_transcription_service,
    cleanup_stt_transcripts,
    ensure_stt_schema,
)
from tests.helpers.audio import create_large_wav, create_silent_wav
from tests.helpers.engine import FakeSpeechToTextEngine


async def _wait_for_status(
    client: AsyncClient,
    transcription_id: uuid.UUID,
    expected: str,
    *,
    timeout: float = 5.0,
) -> dict:
    deadline = asyncio.get_event_loop().time() + timeout
    while asyncio.get_event_loop().time() < deadline:
        response = await client.get(f"/transcriptions/{transcription_id}")
        assert response.status_code == 200
        data = response.json()["data"]
        if data["status"] == expected:
            return data
        await asyncio.sleep(0.05)
    msg = f"Timed out waiting for status {expected}"
    raise AssertionError(msg)


@pytest.fixture
async def flow_client(
    settings_with_storage: Settings,
    fake_engine: FakeSpeechToTextEngine,
) -> AsyncClient:
    schema_engine = create_async_engine(
        settings_with_storage.database_url,
        pool_pre_ping=True,
    )
    await ensure_stt_schema(schema_engine)
    await schema_engine.dispose()

    application = create_app(
        settings_with_storage,
        transcription_engine=fake_engine,
    )
    attach_transcription_service(
        application,
        settings=settings_with_storage,
        engine=fake_engine,
    )
    transport = ASGITransport(app=application)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client

    await cleanup_stt_transcripts(db_session_module.get_session_factory())
    await db_session_module.close_db()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_successful_transcription_flow(
    flow_client: AsyncClient,
    settings_with_storage: Settings,
) -> None:
    recording_id = uuid.uuid4()
    relative_path = f"calls/{recording_id}.wav"
    create_silent_wav(settings_with_storage.recording_storage_dir / relative_path)

    response = await flow_client.post(
        "/transcriptions/process",
        json={
            "recording_id": str(recording_id),
            "storage_path": relative_path,
            "audio_format": "wav",
        },
    )
    assert response.status_code == 202
    body = response.json()["data"]
    transcription_id = body["transcription_id"]
    assert body["status"] == TranscriptionStatus.QUEUED.value

    completed = await _wait_for_status(
        flow_client,
        uuid.UUID(transcription_id),
        TranscriptionStatus.COMPLETED.value,
    )
    assert completed["language"] == "en"
    assert "test transcript" in (completed["transcript_text"] or "")
    assert completed["segments"]
    assert completed["processing_time_ms"] is not None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_language_detection_persisted(
    settings_with_storage: Settings,
) -> None:
    engine = FakeSpeechToTextEngine(language="fr", language_probability=0.87)
    settings = settings_with_storage
    schema_engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    await ensure_stt_schema(schema_engine)
    await schema_engine.dispose()

    application = create_app(settings, transcription_engine=engine)
    attach_transcription_service(application, settings=settings, engine=engine)
    transport = ASGITransport(app=application)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        recording_id = uuid.uuid4()
        relative_path = f"calls/{recording_id}.wav"
        create_silent_wav(settings.recording_storage_dir / relative_path)

        queued = await client.post(
            "/transcriptions/process",
            json={
                "recording_id": str(recording_id),
                "storage_path": relative_path,
            },
        )
        transcription_id = queued.json()["data"]["transcription_id"]
        completed = await _wait_for_status(
            client,
            uuid.UUID(transcription_id),
            TranscriptionStatus.COMPLETED.value,
        )
        assert completed["language"] == "fr"
        assert completed["detected_language_probability"] == pytest.approx(0.87)

    await cleanup_stt_transcripts(db_session_module.get_session_factory())
    await db_session_module.close_db()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_missing_recording_returns_not_found(
    flow_client: AsyncClient,
) -> None:
    response = await flow_client.post(
        "/transcriptions/process",
        json={
            "recording_id": str(uuid.uuid4()),
            "storage_path": "calls/does-not-exist.wav",
        },
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "RECORDING_NOT_FOUND"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_invalid_audio_rejected(
    flow_client: AsyncClient,
    settings_with_storage: Settings,
) -> None:
    bad_path = settings_with_storage.recording_storage_dir / "calls/bad.wav"
    bad_path.parent.mkdir(parents=True, exist_ok=True)
    bad_path.write_bytes(b"")

    response = await flow_client.post(
        "/transcriptions/process",
        json={
            "recording_id": str(uuid.uuid4()),
            "storage_path": "calls/bad.wav",
        },
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "EMPTY_FILE"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_large_recording_processed(
    flow_client: AsyncClient,
    settings_with_storage: Settings,
) -> None:
    recording_id = uuid.uuid4()
    relative_path = f"calls/{recording_id}.wav"
    create_large_wav(
        settings_with_storage.recording_storage_dir / relative_path,
        size_bytes=600_000,
    )

    response = await flow_client.post(
        "/transcriptions/process",
        json={
            "recording_id": str(recording_id),
            "storage_path": relative_path,
        },
    )
    assert response.status_code == 202
    transcription_id = response.json()["data"]["transcription_id"]
    completed = await _wait_for_status(
        flow_client,
        uuid.UUID(transcription_id),
        TranscriptionStatus.COMPLETED.value,
    )
    assert completed["transcript_text"]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_processing_failure_marks_failed(
    settings_with_storage: Settings,
) -> None:
    schema_engine = create_async_engine(
        settings_with_storage.database_url,
        pool_pre_ping=True,
    )
    await ensure_stt_schema(schema_engine)
    await schema_engine.dispose()

    db_session_module.init_db(
        database_url=settings_with_storage.database_url,
        echo=False,
    )
    failing_engine = FakeSpeechToTextEngine(should_fail=True)
    application = create_app(settings_with_storage, transcription_engine=failing_engine)
    attach_transcription_service(
        application,
        settings=settings_with_storage,
        engine=failing_engine,
    )
    transport = ASGITransport(app=application)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        recording_id = uuid.uuid4()
        relative_path = f"calls/{recording_id}.wav"
        create_silent_wav(settings_with_storage.recording_storage_dir / relative_path)

        queued = await client.post(
            "/transcriptions/process",
            json={
                "recording_id": str(recording_id),
                "storage_path": relative_path,
            },
        )
        transcription_id = queued.json()["data"]["transcription_id"]
        failed = await _wait_for_status(
            client,
            uuid.UUID(transcription_id),
            TranscriptionStatus.FAILED.value,
        )
        assert failed["error_message"]
        assert failed["status"] == TranscriptionStatus.FAILED.value

    await cleanup_stt_transcripts(db_session_module.get_session_factory())
    await db_session_module.close_db()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_get_transcription_not_found(flow_client: AsyncClient) -> None:
    response = await flow_client.get(f"/transcriptions/{uuid.uuid4()}")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "TRANSCRIPTION_NOT_FOUND"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_backend_notification_sent_on_completion(
    settings_with_storage: Settings,
    fake_engine: FakeSpeechToTextEngine,
) -> None:
    schema_engine = create_async_engine(
        settings_with_storage.database_url,
        pool_pre_ping=True,
    )
    await ensure_stt_schema(schema_engine)
    await schema_engine.dispose()

    db_session_module.init_db(
        database_url=settings_with_storage.database_url,
        echo=False,
    )
    settings = Settings(
        **{
            **settings_with_storage.model_dump(),
            "backend_webhook_url": "http://backend.test/webhooks/transcription",
        }
    )
    application = create_app(settings, transcription_engine=fake_engine)
    attach_transcription_service(application, settings=settings, engine=fake_engine)
    transport = ASGITransport(app=application)

    with patch(
        "stt.transcription.service.notify_backend",
        new_callable=AsyncMock,
    ) as mock_notify:
        async with AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as client:
            recording_id = uuid.uuid4()
            relative_path = f"calls/{recording_id}.wav"
            create_silent_wav(settings.recording_storage_dir / relative_path)

            queued = await client.post(
                "/transcriptions/process",
                json={
                    "recording_id": str(recording_id),
                    "storage_path": relative_path,
                },
            )
            transcription_id = queued.json()["data"]["transcription_id"]
            await _wait_for_status(
                client,
                uuid.UUID(transcription_id),
                TranscriptionStatus.COMPLETED.value,
            )

    mock_notify.assert_awaited()
    payload = mock_notify.await_args.kwargs["payload"]
    assert payload["status"] == TranscriptionStatus.COMPLETED.value
    assert payload["recording_id"] == str(recording_id)

    await cleanup_stt_transcripts(db_session_module.get_session_factory())
    await db_session_module.close_db()
