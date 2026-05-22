"""Centralized application settings, loaded from .env via pydantic-settings."""

from __future__ import annotations

from pathlib import Path
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


# Project root (two levels up from this file: backend/app/config.py).
PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # App
    app_env: str = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    app_log_level: str = "INFO"
    app_cors_origins: str = "http://localhost:5173"

    # Security
    jwt_secret: str = "change_me"
    jwt_algorithm: str = "HS256"
    jwt_access_token_ttl_minutes: int = 60
    jwt_refresh_token_ttl_days: int = 7
    app_encryption_key: str = ""

    # OpenAI
    openai_api_key: str = ""
    openai_base_url: str = ""
    openai_llm_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"
    openai_temperature: float = 0.2

    # Optional Ollama
    ollama_base_url: str = ""
    ollama_model: str = "llama3"

    # Rasa
    rasa_server_url: str = ""
    rasa_timeout_seconds: int = 10

    # Database / cache
    database_url: str = "sqlite:///./data/app.db"
    redis_url: str = "redis://localhost:6379/0"

    # ChromaDB
    chroma_host: str = ""
    chroma_port: int = 8001
    chroma_persist_dir: str = "./data/chroma"
    chroma_collection: str = "knowledge_base"

    # Documents / RAG
    upload_dir: str = "./data/uploads"
    max_upload_mb: int = 20
    chunk_size: int = 800
    chunk_overlap: int = 120
    rag_top_k: int = 5
    rag_min_score: float = 0.15
    low_confidence_threshold: float = 0.35

    # Conversational memory (LangChain + LangGraph)
    memory_recent_turns: int = 8       # keep this many most-recent turns verbatim
    memory_summary_threshold: int = 12 # summarize older turns once we exceed this many

    # URL ingestion
    url_fetch_timeout_seconds: int = 15
    url_max_bytes: int = 5_000_000     # 5 MB cap on fetched HTML/text

    # SMTP
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_address: str = "support@example.com"

    # ----- helpers -----
    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.app_cors_origins.split(",") if o.strip()]

    @property
    def upload_dir_path(self) -> Path:
        return _resolve_path(self.upload_dir)

    @property
    def chroma_persist_dir_path(self) -> Path:
        return _resolve_path(self.chroma_persist_dir)

    @field_validator("openai_temperature")
    @classmethod
    def _validate_temp(cls, v: float) -> float:
        return max(0.0, min(2.0, float(v)))


def _resolve_path(p: str) -> Path:
    path = Path(p)
    return path if path.is_absolute() else (PROJECT_ROOT / path).resolve()


_settings: Settings | None = None


def get_settings() -> Settings:
    """Return a process-wide settings singleton."""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
