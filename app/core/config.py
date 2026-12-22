from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Taree2ak AI"
    app_version: str = "1.0.0"
    api_v1_prefix: str = "/api/v1"
    environment: str = "development"
    debug: bool = False

    # Security / JWT
    jwt_secret_key: str = Field(
        default="dev-only-change-me-in-production-taree2ak-secret-key-2026",
        min_length=16,
    )
    jwt_algorithm: str = "HS256"
    access_token_expire_seconds: int = 900  # 15 minutes
    refresh_token_expire_seconds: int = 60 * 60 * 24 * 7  # 7 days

    # Database (SQLite default for zero-config local run; Postgres/PostGIS/pgvector in prod)
    database_url: str = f"sqlite:///{(BASE_DIR / 'taree2ak.db').as_posix()}"

    # Private media storage (outside public static folder)
    media_storage_dir: str = str(BASE_DIR / "private_storage" / "uploads")
    max_upload_size_bytes: int = 5 * 1024 * 1024  # 5 MB
    max_image_dimension: int = 4096
    allowed_image_mime_types: List[str] = [
        "image/jpeg",
        "image/png",
        "image/webp",
    ]

    # External AI providers (optional — falls back to deterministic local Arabic/EN adapters)
    llm_api_base_url: str = ""
    llm_api_key: str = ""
    llm_model: str = "gpt-4o-mini"
    vision_model: str = "gpt-4o-mini"
    ai_timeout_seconds: float = 15.0
    simulate_ai_outage: bool = False

    # Rate limiting (requests per minute per IP)
    rate_limit_enabled: bool = True
    rate_limit_auth_per_minute: int = 30
    rate_limit_chat_per_minute: int = 40
    rate_limit_upload_per_minute: int = 20

    # CORS
    cors_origins: List[str] = ["*"]

    # Seed demo data on startup
    seed_demo_data: bool = True


@lru_cache
def get_settings() -> Settings:
    return Settings()
