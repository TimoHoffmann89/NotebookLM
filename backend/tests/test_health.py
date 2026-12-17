from contextlib import asynccontextmanager
from unittest.mock import AsyncMock

import pytest
from httpx import ASGITransport, AsyncClient

from app import main
from app.core.config import Settings
from app.main import create_app


async def test_health_returns_ok() -> None:
    transport = ASGITransport(app=create_app())
    async with AsyncClient(transport=transport, base_url="https://testserver") as client:
        response = await client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_app_startup_resumes_interrupted_sources(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    recovery = AsyncMock()

    @asynccontextmanager
    async def fake_session():
        yield object()

    monkeypatch.setattr(main, "get_sessionmaker", lambda: fake_session)
    monkeypatch.setattr(main.source_service, "recover_unfinished_sources", recovery)
    app = create_app(settings)

    async with app.router.lifespan_context(app):
        await app.state.source_recovery_task

    recovery.assert_awaited_once()
    args, _ = recovery.call_args
    assert args[1:] == (
        settings.upload_dir,
        settings.max_pdf_pages,
        settings.embedding_cache_dir,
    )
