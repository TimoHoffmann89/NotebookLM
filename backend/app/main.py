import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.api import auth, chat, health, notebooks, sources
from app.core.config import Settings, get_settings
from app.core.csrf import OriginCheckMiddleware
from app.core.db import get_sessionmaker
from app.core.static import mount_frontend
from app.services import sources as source_service
from app.services.llm import OpenAICompatibleClient
from app.services.rate_limit import LoginRateLimiter

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        recovery_task = asyncio.create_task(_recover_unfinished_sources(settings))
        app.state.source_recovery_task = recovery_task
        try:
            yield
        finally:
            recovery_task.cancel()
            try:
                await recovery_task
            except asyncio.CancelledError:
                pass

    app = FastAPI(title="NotebookLM", lifespan=lifespan)
    app.state.settings = settings
    app.state.llm_client = OpenAICompatibleClient(settings)
    app.state.login_limiter = LoginRateLimiter(
        settings.login_max_attempts, settings.login_window_seconds
    )
    app.add_middleware(OriginCheckMiddleware, allowed_origins=settings.origins)

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse({"detail": "Ungültige Eingabe."}, status_code=422)

    app.include_router(health.router, prefix="/api")
    app.include_router(auth.router, prefix="/api")
    app.include_router(notebooks.router, prefix="/api")
    app.include_router(sources.router, prefix="/api")
    app.include_router(chat.router, prefix="/api")
    if settings.static_dir:
        mount_frontend(app, Path(settings.static_dir))
    return app


async def _recover_unfinished_sources(settings: Settings) -> None:
    try:
        async with get_sessionmaker()() as db:
            await source_service.recover_unfinished_sources(
                db,
                settings.upload_dir,
                settings.max_pdf_pages,
                settings.embedding_cache_dir,
            )
    except SQLAlchemyError:
        logger.exception("Could not resume interrupted PDF processing.")


app = create_app()
