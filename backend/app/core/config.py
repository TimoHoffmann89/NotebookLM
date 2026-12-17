from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://notebooklm:notebooklm@localhost:5432/notebooklm"
    session_ttl_days: int = 14
    login_max_attempts: int = 5
    login_window_seconds: int = 900


@lru_cache
def get_settings() -> Settings:
    return Settings()
