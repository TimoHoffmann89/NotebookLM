from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api import auth, chat, health, notebooks, sources
from app.core.config import Settings, get_settings
from app.core.csrf import OriginCheckMiddleware
from app.core.static import mount_frontend
from app.services.llm import OpenAICompatibleClient
from app.services.rate_limit import LoginRateLimiter


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(title="NotebookLM")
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


app = create_app()
