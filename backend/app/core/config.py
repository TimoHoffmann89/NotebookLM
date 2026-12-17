from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://notebooklm:notebooklm@localhost:5432/notebooklm"
    registration_enabled: bool = True
    session_ttl_days: int = 14
    session_cookie_name: str = "session"
    cookie_secure: bool = True
    allowed_origins: str = "http://localhost:5173,http://localhost:8000"
    login_max_attempts: int = 5
    login_window_seconds: int = 900
    static_dir: str | None = None
    upload_dir: Path = Path("data/uploads")
    max_upload_bytes: int = Field(default=25 * 1024 * 1024, gt=0)
    max_pdf_pages: int = Field(default=500, gt=0)
    embedding_cache_dir: Path = Path("data/models")
    retrieval_score_threshold: float = Field(default=0.35, ge=0, le=1)
    retrieval_limit: int = Field(default=4, gt=0, le=20)
    llm_base_url: str | None = None
    llm_model: str | None = None
    llm_api_key: SecretStr | None = None
    llm_max_tokens: int = Field(default=256, gt=0, le=4096)
    llm_timeout_seconds: float = Field(default=120, gt=0)

    @property
    def origins(self) -> set[str]:
        return {origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()
