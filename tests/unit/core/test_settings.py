"""Settings unit tests."""

from stt.core.config.settings import Settings, _normalize_async_database_url


def test_normalize_neon_sync_url_to_asyncpg() -> None:
    url = (
        "postgresql://user:pass@host/db"
        "?sslmode=require&channel_binding=require"
    )
    normalized = _normalize_async_database_url(url)
    assert normalized.startswith("postgresql+asyncpg://")
    assert "ssl=require" in normalized
    assert "channel_binding" not in normalized


def test_settings_accepts_plain_postgresql_url() -> None:
    settings = Settings(
        database_url="postgresql://user:pass@host/stt?sslmode=require",
    )
    assert settings.database_url.startswith("postgresql+asyncpg://")
