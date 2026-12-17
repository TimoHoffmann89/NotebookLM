from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from app.api.deps import CurrentUser, DbDep, SettingsDep, get_login_limiter
from app.api.schemas import LoginRequest, RegisterRequest, UserOut
from app.core.config import Settings
from app.models import User
from app.services import auth
from app.services.rate_limit import LoginRateLimiter

router = APIRouter(prefix="/auth", tags=["auth"])

LimiterDep = Annotated[LoginRateLimiter, Depends(get_login_limiter)]


async def _start_session(db: DbDep, user: User, response: Response, settings: Settings) -> None:
    token = await auth.create_session(db, user, timedelta(days=settings.session_ttl_days))
    response.set_cookie(
        settings.session_cookie_name,
        token,
        max_age=int(timedelta(days=settings.session_ttl_days).total_seconds()),
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )


@router.post("/register", status_code=201)
async def register(
    body: RegisterRequest, response: Response, db: DbDep, settings: SettingsDep
) -> UserOut:
    if not settings.registration_enabled:
        raise HTTPException(status_code=403, detail="Die Registrierung ist derzeit deaktiviert.")
    try:
        user = await auth.register_user(db, body.username, body.password)
    except auth.UsernameTakenError:
        raise HTTPException(
            status_code=409, detail="Dieser Benutzername ist bereits vergeben."
        ) from None
    await _start_session(db, user, response, settings)
    return UserOut.model_validate(user)


@router.post("/login")
async def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    db: DbDep,
    settings: SettingsDep,
    limiter: LimiterDep,
) -> UserOut:
    client_ip = request.client.host if request.client else "unknown"
    try:
        user = await auth.authenticate(db, body.username, body.password, limiter, client_ip)
    except auth.TooManyAttemptsError:
        raise HTTPException(
            status_code=429,
            detail="Zu viele Anmeldeversuche. Bitte versuche es später erneut.",
        ) from None
    except auth.InvalidCredentialsError:
        raise HTTPException(
            status_code=401, detail="Benutzername oder Passwort ist falsch."
        ) from None
    await _start_session(db, user, response, settings)
    return UserOut.model_validate(user)


@router.post("/logout", status_code=204)
async def logout(request: Request, db: DbDep, settings: SettingsDep) -> Response:
    token = request.cookies.get(settings.session_cookie_name)
    if token:
        await auth.delete_session(db, token)
    response = Response(status_code=204)
    response.delete_cookie(
        settings.session_cookie_name,
        path="/",
        secure=settings.cookie_secure,
        httponly=True,
        samesite="lax",
    )
    return response


@router.get("/me")
async def me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)
