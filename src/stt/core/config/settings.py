"""Application settings."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _normalize_async_database_url(url: str) -> str:
    """Ensure the async engine uses asyncpg (Neon often provides sync URLs)."""
    normalized = url.replace("postgresql+psycopg2://", "postgresql+asyncpg://")
    normalized = normalized.replace("postgresql+psycopg://", "postgresql+asyncpg://")
    if normalized.startswith("postgresql://"):
        normalized = normalized.replace("postgresql://", "postgresql+asyncpg://", 1)

    normalized = normalized.replace("sslmode=require", "ssl=require")
    normalized = normalized.replace("&channel_binding=require", "")
    normalized = normalized.replace("channel_binding=require&", "")
    normalized = normalized.replace("?channel_binding=require", "")
    return normalized


def _find_env_file() -> Path | None:
    current = Path(__file__).resolve().parent
    for directory in (current, *current.parents):
        if (directory / "pyproject.toml").exists():
            env_path = directory / ".env"
            return env_path if env_path.is_file() else None
    return None


_ENV_FILE = _find_env_file()

WhisperModelSize = Literal["tiny", "base", "small", "medium", "large"]


class Settings(BaseSettings):
    """Central configuration for the STT microservice."""

    model_config = SettingsConfigDict(
        env_file=_ENV_FILE,
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_env: str = "development"
    app_name: str = "ScamShield STT"
    debug: bool = False
    log_level: str = "INFO"
    api_port: int = 8001

    database_url: str = "postgresql+asyncpg://USER:PASSWORD@HOST/stt?ssl=require"
    database_echo: bool = False

    recording_storage_root: str = "../Backend/storage/recordings"
    whisper_model_size: WhisperModelSize = "base"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"
    whisper_engine: str = "faster-whisper"
    max_concurrent_jobs: int = 2
    transcription_timeout_seconds: int = 600

    backend_webhook_url: str | None = None
    backend_webhook_secret: str | None = None
    backend_webhook_timeout_seconds: int = 15

    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:8000", "http://localhost:8081"]
    )

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        return _normalize_async_database_url(value)

    @property
    def recording_storage_dir(self) -> Path:
        root = Path(self.recording_storage_root)
        if root.is_absolute():
            return root.resolve()
        env_file = _find_env_file()
        base = env_file.parent if env_file is not None else Path.cwd()
        return (base / root).resolve()

    @property
    def database_url_sync(self) -> str:
        url = self.database_url.replace("+asyncpg", "+psycopg")
        return url.replace("ssl=require", "sslmode=require")


@lru_cache
def get_settings() -> Settings:
    return Settings()
