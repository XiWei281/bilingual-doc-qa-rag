"""Application settings, read from environment variables (spec section 12)."""

import sys
from functools import lru_cache

from pydantic import Field, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Required: the backend refuses to start without it (spec section 10).
    gemini_api_key: str = Field(min_length=1)

    chat_model: str = "gemini-3.5-flash-lite"
    embedding_model: str = "gemini-embedding-001"
    embedding_dim: int = 768
    ocr_model: str = "gemini-3.5-flash-lite"
    ocr_min_chars: int = 50
    ocr_min_image_area: float = 0.1
    max_ocr_pages: int = 100

    chunk_size: int = 1000
    chunk_overlap: int = 150
    top_k: int = 6
    candidates: int = 20
    min_score: float = 0.5

    max_upload_mb: int = 20
    upload_dir: str = "/data/uploads"

    database_url: str = "postgresql+psycopg://rag:rag@db:5432/rag"
    cors_origins: list[str] = ["http://localhost:3000"]
    # Shared code required in the X-Access-Key header when the app is reachable from the
    # internet (spec 6.2). Empty = no check (local use).
    access_key: str = ""


@lru_cache
def get_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as exc:
        missing = ", ".join(str(e["loc"][0]).upper() for e in exc.errors())
        sys.exit(f"Invalid or missing configuration: {missing}. Set it in .env (see .env.example).")
