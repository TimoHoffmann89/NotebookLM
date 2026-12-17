from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.db import get_session
from app.models import User
from app.services import auth
from app.services.llm import LLMClient
from app.services.rate_limit import LoginRateLimiter


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_login_limiter(request: Request) -> LoginRateLimiter:
    return request.app.state.login_limiter


def get_llm_client(request: Request) -> LLMClient:
    return request.app.state.llm_client


SettingsDep = Annotated[Settings, Depends(get_app_settings)]
DbDep = Annotated[AsyncSession, Depends(get_session)]
LLMDep = Annotated[LLMClient, Depends(get_llm_client)]


async def get_current_user(request: Request, db: DbDep, settings: SettingsDep) -> User:
    token = request.cookies.get(settings.session_cookie_name)
    user = await auth.get_user_by_token(db, token) if token else None
    if user is None:
        raise HTTPException(status_code=401, detail="Nicht angemeldet.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
