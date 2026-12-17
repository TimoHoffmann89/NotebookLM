import os
from collections.abc import AsyncIterator, Callable
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import Settings
from app.core.db import get_session
from app.main import create_app
from app.services import embeddings

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://notebooklm:notebooklm@localhost:5432/notebooklm_test",
)
BACKEND_DIR = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def alembic_config() -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", TEST_DATABASE_URL.replace("%", "%%"))
    return config


@pytest.fixture(scope="session")
def migrated_database(alembic_config: Config) -> None:
    command.upgrade(alembic_config, "head")


@pytest.fixture
async def engine(migrated_database: None) -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
    yield engine
    await engine.dispose()


@pytest.fixture
async def db_session(engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    """Session inside an outer transaction that is rolled back after each test."""
    async with engine.connect() as connection:
        transaction = await connection.begin()
        session = AsyncSession(
            bind=connection,
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        )
        try:
            yield session
        finally:
            await session.close()
            await transaction.rollback()


ORIGIN = "https://testserver"


class FakeLLM:
    def __init__(self) -> None:
        self.calls: list[list[dict[str, str]]] = []

    async def complete(self, messages: list[dict[str, str]]) -> str:
        self.calls.append(messages)
        if "eigenständige Suchfrage" in messages[0]["content"]:
            return "E5 Suchfrage"
        return "Antwort aus den Quellen [1]. [999]"


@pytest.fixture(autouse=True)
def fake_embedding_calls(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_passages(texts: list[str], cache_dir: Path) -> list[list[float]]:
        return [[1.0] + [0.0] * 383 for _ in texts]

    async def fake_query(text: str, cache_dir: Path) -> list[float]:
        return [1.0] + [0.0] * 383

    monkeypatch.setattr(embeddings, "embed_passages", fake_passages)
    monkeypatch.setattr(embeddings, "embed_query", fake_query)


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        database_url=TEST_DATABASE_URL,
        cookie_secure=True,
        allowed_origins=ORIGIN,
        login_max_attempts=3,
        login_window_seconds=60,
        upload_dir=tmp_path,
    )


@pytest.fixture
def make_app(db_session: AsyncSession) -> Callable[[Settings], FastAPI]:
    def factory(settings: Settings) -> FastAPI:
        app = create_app(settings)
        app.state.llm_client = FakeLLM()

        async def override_session() -> AsyncIterator[AsyncSession]:
            yield db_session

        app.dependency_overrides[get_session] = override_session
        return app

    return factory


@pytest.fixture
def app(make_app: Callable[[Settings], FastAPI], settings: Settings) -> FastAPI:
    return make_app(settings)


@pytest.fixture
async def new_client(app: FastAPI) -> AsyncIterator[Callable[..., AsyncClient]]:
    """Factory for independent clients (own cookie jar) against the same app."""
    clients: list[AsyncClient] = []

    def factory(origin: str | None = ORIGIN, target: FastAPI | None = None) -> AsyncClient:
        headers = {"Origin": origin} if origin else {}
        client = AsyncClient(
            transport=ASGITransport(app=target or app), base_url=ORIGIN, headers=headers
        )
        clients.append(client)
        return client

    yield factory
    for client in clients:
        await client.aclose()


@pytest.fixture
def client(new_client: Callable[..., AsyncClient]) -> AsyncClient:
    return new_client()
