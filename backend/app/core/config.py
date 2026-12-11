"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Literal
from urllib.parse import quote_plus

from pydantic import Field, computed_field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="POSTGRES_", extra="ignore")

    host: str = Field(default="localhost")
    port: int = Field(default=5432)
    db: str = Field(default="knowledgeai")
    user: str = Field(default="knowledgeai")
    password: str = Field(default="changeme_in_dev")

    @computed_field  # type: ignore[prop-decorator]
    @property
    def async_url(self) -> str:
        return f"postgresql+asyncpg://{self.user}:{self.password}@{self.host}:{self.port}/{self.db}"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def sync_url(self) -> str:
        return (
            f"postgresql+psycopg2://{self.user}:{self.password}@{self.host}:{self.port}/{self.db}"
        )


class AppSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="APP_", extra="ignore")

    env: Literal["development", "production", "test"] = Field(default="development")
    secret_key: str = Field(default="change_me_in_production_min_32_chars_long")
    debug: bool = Field(default=True)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(default="INFO")

    # From non-prefixed var
    cors_origins: list[str] = Field(default=["http://localhost:5173"])

    model_config = SettingsConfigDict(extra="ignore")

    @classmethod
    def model_post_init(cls, __context: object) -> None:
        pass


class FileSettings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    upload_dir: str = Field(default="./uploads", alias="UPLOAD_DIR")
    max_upload_size_mb: int = Field(default=50, alias="MAX_UPLOAD_SIZE_MB")
    allowed_extensions: list[str] = Field(
        default=["pdf", "txt", "md", "docx"],
        alias="ALLOWED_EXTENSIONS",
    )

    @field_validator("allowed_extensions", mode="before")
    @classmethod
    def parse_extensions(cls, v: object) -> list[str]:
        if isinstance(v, str):
            return [ext.strip().lower() for ext in v.split(",")]
        return v  # type: ignore[return-value]

    @computed_field  # type: ignore[prop-decorator]
    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024


class EmbeddingSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="EMBEDDING_", extra="ignore")

    provider: Literal["ollama", "openai", "none"] = Field(default="ollama")
    model: str = Field(default="nomic-embed-text")
    dimensions: int = Field(default=768)
    ollama_base_url: str = Field(default="http://localhost:11434", alias="OLLAMA_BASE_URL")
    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")
    openai_embedding_model: str = Field(
        default="text-embedding-3-small", alias="OPENAI_EMBEDDING_MODEL"
    )
    openai_embedding_dimensions: int = Field(default=1536, alias="OPENAI_EMBEDDING_DIMENSIONS")


class LLMSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="LLM_", extra="ignore")

    provider: Literal["ollama", "openai", "none"] = Field(default="ollama")
    model: str = Field(default="llama3.2")
    temperature: float = Field(default=0.1)
    max_tokens: int = Field(default=2048)
    timeout_seconds: int = Field(default=120)
    ollama_base_url: str = Field(default="http://localhost:11434", alias="OLLAMA_BASE_URL")
    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")


class RAGSettings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    chunk_size: int = Field(default=512, alias="CHUNK_SIZE")
    chunk_overlap: int = Field(default=64, alias="CHUNK_OVERLAP")
    retrieval_top_k: int = Field(default=5, alias="RETRIEVAL_TOP_K")
    retrieval_score_threshold: float = Field(default=0.3, alias="RETRIEVAL_SCORE_THRESHOLD")


class APISettings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    max_question_length: int = Field(default=2000, alias="API_MAX_QUESTION_LENGTH")
    max_conversation_title_length: int = Field(
        default=200, alias="API_MAX_CONVERSATION_TITLE_LENGTH"
    )


class Settings(BaseSettings):
    """Top-level settings aggregating all configuration groups."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),  # works from both backend/ and project root
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Override DATABASE_URL entirely if provided
    database_url: str | None = Field(default=None, alias="DATABASE_URL")

    # CORS from env
    cors_origins: list[str] = Field(default=["http://localhost:5173"])

    # APP_ prefixed
    app_env: Literal["development", "production", "test"] = Field(default="development")
    app_secret_key: str = Field(default="change_me_in_production_min_32_chars_long")
    app_debug: bool = Field(default=True)
    app_log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(default="INFO")

    # POSTGRES_ prefixed
    postgres_host: str = Field(default="localhost")
    postgres_port: int = Field(default=5432)
    postgres_db: str = Field(default="knowledgeai")
    postgres_user: str = Field(default="knowledgeai")
    postgres_password: str = Field(default="changeme_in_dev")

    # File settings
    upload_dir: str = Field(default="./uploads")
    max_upload_size_mb: int = Field(default=50)
    allowed_extensions: list[str] = Field(default=["pdf", "txt", "md", "docx"])

    # Embedding settings
    embedding_provider: Literal["ollama", "openai", "none"] = Field(default="ollama")
    embedding_model: str = Field(default="nomic-embed-text")
    embedding_dimensions: int = Field(default=768)
    ollama_base_url: str = Field(default="http://localhost:11434")
    openai_api_key: str | None = Field(default=None)
    openai_embedding_model: str = Field(default="text-embedding-3-small")
    openai_embedding_dimensions: int = Field(default=1536)

    # LLM settings
    llm_provider: Literal["ollama", "openai", "none"] = Field(default="ollama")
    llm_model: str = Field(default="llama3.2")
    llm_temperature: float = Field(default=0.1)
    llm_max_tokens: int = Field(default=2048)
    llm_timeout_seconds: int = Field(default=120)

    # RAG settings
    chunk_size: int = Field(default=512)
    chunk_overlap: int = Field(default=64)
    retrieval_top_k: int = Field(default=5)
    retrieval_score_threshold: float = Field(default=0.3)

    # API settings
    api_max_question_length: int = Field(default=2000)
    api_max_conversation_title_length: int = Field(default=200)

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors(cls, v: object) -> list[str]:
        if isinstance(v, str):
            # Accept both JSON array '["url"]' and comma-separated 'url1,url2'
            stripped = v.strip()
            if stripped.startswith("["):
                import json

                parsed: list[str] = json.loads(stripped)
                return parsed
            return [o.strip() for o in stripped.split(",") if o.strip()]
        return v  # type: ignore[return-value]

    @field_validator("allowed_extensions", mode="before")
    @classmethod
    def parse_extensions(cls, v: object) -> list[str]:
        if isinstance(v, str):
            import json as _json

            stripped = v.strip()
            if stripped.startswith("["):
                return [e.lower() for e in _json.loads(stripped)]
            return [ext.strip().lower() for ext in stripped.split(",") if ext.strip()]
        return v  # type: ignore[return-value]

    @computed_field  # type: ignore[prop-decorator]
    @property
    def async_database_url(self) -> str:
        if self.database_url:
            url = self.database_url
            if url.startswith("postgresql://") and "+asyncpg" not in url:
                url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
            return url
        # URL-encode password so special chars like @, #, $ don't break the DSN
        encoded_password = quote_plus(self.postgres_password)
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{encoded_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @computed_field  # type: ignore[prop-decorator]
    @property
    def active_embedding_dimensions(self) -> int:
        if self.embedding_provider == "openai":
            return self.openai_embedding_dimensions
        return self.embedding_dimensions

    def get_upload_dir(self) -> str:
        """Return resolved absolute upload directory path."""
        path = os.path.abspath(self.upload_dir)
        os.makedirs(path, exist_ok=True)
        return path


@lru_cache
def get_settings() -> Settings:
    return Settings()
