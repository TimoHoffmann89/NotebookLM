from functools import lru_cache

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

    @property
    def origins(self) -> set[str]:
        return {origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()
