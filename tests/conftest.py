"""Shared pytest fixtures."""

import os
from collections.abc import AsyncGenerator, Generator
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from stt.bootstrap.app_factory import create_app
from stt.core.config.settings import Settings, get_settings
from stt.infrastructure.database import session as db_session_module
from stt.infrastructure.database.base import Base
from stt.infrastructure.models.transcript import Transcript
from tests.helpers.app import (
    attach_transcription_service,
    cleanup_stt_transcripts,
    ensure_stt_schema,
)
from tests.helpers.engine import FakeSpeechToTextEngine


@pytest.fixture(scope="session")
def test_settings() -> Settings:
    env_settings = Settings()
    return Settings(
        app_env="development",
        debug=True,
        log_level="WARNING",
        database_url=os.getenv("TEST_DATABASE_URL", env_settings.database_url),
        whisper_model_size="tiny",
        max_concurrent_jobs=2,
        transcription_timeout_seconds=30,
        backend_webhook_url=None,
    )


@pytest.fixture
def settings(test_settings: Settings) -> Generator[Settings, None, None]:
    get_settings.cache_clear()
    os.environ["APP_ENV"] = test_settings.app_env
    os.environ["DATABASE_URL"] = test_settings.database_url
    yield test_settings
    get_settings.cache_clear()


@pytest.fixture
def recording_storage_dir(tmp_path: Path) -> Path:
    storage = tmp_path / "recordings"
    storage.mkdir()
    return storage


@pytest.fixture
def settings_with_storage(
    test_settings: Settings,
    recording_storage_dir: Path,
) -> Settings:
    return Settings(
        app_env=test_settings.app_env,
        debug=test_settings.debug,
        log_level=test_settings.log_level,
        database_url=test_settings.database_url,
        recording_storage_root=str(recording_storage_dir),
        whisper_model_size=test_settings.whisper_model_size,
        max_concurrent_jobs=test_settings.max_concurrent_jobs,
        transcription_timeout_seconds=test_settings.transcription_timeout_seconds,
        backend_webhook_url=test_settings.backend_webhook_url,
    )


@pytest.fixture
def fake_engine() -> FakeSpeechToTextEngine:
    return FakeSpeechToTextEngine()


@pytest.fixture
async def initialized_app(
    settings_with_storage: Settings,
    fake_engine: FakeSpeechToTextEngine,
) -> AsyncGenerator:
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

    yield application

    await cleanup_stt_transcripts(db_session_module.get_session_factory())
    await db_session_module.close_db()


@pytest.fixture
async def client(initialized_app) -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=initialized_app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac


@pytest.fixture
async def db_session(settings: Settings) -> AsyncGenerator[AsyncSession, None]:
    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    async with session_factory() as session:
        yield session

    async with session_factory() as session:
        await session.execute(delete(Transcript))
        await session.commit()

    await engine.dispose()
