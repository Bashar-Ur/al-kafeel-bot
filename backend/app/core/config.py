"""Runtime configuration loaded from the environment and `.env`."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_ROOT.parent

_ENV_FILES = tuple(
    path
    for path in (REPO_ROOT / ".env", BACKEND_ROOT / ".env")
    if path.is_file()
)


def resolve_database_url(url: str) -> str:
    """Resolve a relative SQLite path against the repository root.

    Non-SQLite URLs are returned unchanged so PostgreSQL and MySQL switches
    stay limited to ``DATABASE_URL``.
    """
    if not url.startswith("sqlite:"):
        return url
    if url in {"sqlite://", "sqlite:///:memory:"} or ":memory:" in url:
        return url

    prefix = "sqlite:///"
    if not url.startswith(prefix):
        return url

    raw_path = url[len(prefix) :]
    if raw_path.startswith(":memory:"):
        return url

    path = Path(raw_path)
    if not path.is_absolute():
        path = (REPO_ROOT / path).resolve()
    return prefix + path.as_posix()


def resolve_repo_path(value: str) -> Path:
    """Resolve a relative filesystem path from the repository root."""
    path = Path(value)
    if path.is_absolute():
        return path
    return (REPO_ROOT / path).resolve()


class Settings(BaseSettings):
    """Application settings.

    Every field maps to an environment variable of the same name
    (case-insensitive). Defaults keep a fresh clone runnable for local SQLite.
    """

    model_config = SettingsConfigDict(
        env_file=_ENV_FILES or None,
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    environment: str = "development"
    log_level: str = "INFO"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    app_name: str = "Al-Kafeel Bot"
    api_prefix: str = "/api"

    database_url: str = "sqlite:///./backend/al_kafeel.db"

    jwt_secret: str = "change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 7

    llm_provider: str = "openai"
    llm_api_key: str = ""
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"

    embedding_model: str = Field(
        default="intfloat/multilingual-e5-small",
        validation_alias=AliasChoices("EMBEDDING_MODEL", "EMBEDDING_MODEL_NAME"),
        description="Sentence-transformers embedding model name or path.",
    )
    index_storage_path: str = Field(
        default="backend/storage/index",
        validation_alias=AliasChoices("INDEX_STORAGE_PATH", "INDEX_PATH"),
        description="Path to serialized hybrid index files.",
    )
    vector_store_path: str = "data/chroma"
    similarity_threshold: float = 0.70
    top_k: int = 5

    cors_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173",
        description="Comma-separated list of allowed browser origins.",
    )

    @field_validator("similarity_threshold")
    @classmethod
    def threshold_in_unit_interval(cls, value: float) -> float:
        """Reject retrieval thresholds outside 0..1."""
        if not 0.0 <= value <= 1.0:
            raise ValueError("SIMILARITY_THRESHOLD must be between 0 and 1")
        return value

    @field_validator("top_k")
    @classmethod
    def top_k_is_positive(cls, value: int) -> int:
        """Reject a non-positive retrieval depth."""
        if value < 1:
            raise ValueError("TOP_K must be at least 1")
        return value

    @field_validator("log_level")
    @classmethod
    def normalize_log_level(cls, value: str) -> str:
        """Store log level in upper case."""
        return value.upper()

    def cors_origin_list(self) -> list[str]:
        """Return CORS origins parsed from the comma-separated env value."""
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    def vector_store_dir(self) -> Path:
        """Absolute directory for the local vector index."""
        return resolve_repo_path(self.vector_store_path)

    def index_storage_dir(self) -> Path:
        """Absolute directory for the hybrid index storage."""
        return resolve_repo_path(self.index_storage_path)

    @property
    def embedding_model_name(self) -> str:
        """Backwards compatibility alias for embedding_model."""
        return self.embedding_model


_DEV_ENVIRONMENTS = {"development", "dev", "local", "test", "testing"}


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings object."""
    settings = Settings()
    if settings.environment.strip().lower() not in _DEV_ENVIRONMENTS and settings.jwt_secret.strip() in {
        "",
        "change-me",
    }:
        raise RuntimeError("JWT_SECRET must be set to a unique value outside development mode")
    return settings


settings = get_settings()
