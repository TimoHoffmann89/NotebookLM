import asyncio
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import (
    DUMMY_HASH,
    generate_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.models import User, UserSession
from app.services.rate_limit import LoginRateLimiter


class UsernameTakenError(Exception):
    pass


class InvalidCredentialsError(Exception):
    pass


class TooManyAttemptsError(Exception):
    pass


async def register_user(db: AsyncSession, username: str, password: str) -> User:
    password_hash = await asyncio.to_thread(hash_password, password)
    user = User(username=username, password_hash=password_hash)
    db.add(user)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise UsernameTakenError from exc
    return user


async def authenticate(
    db: AsyncSession,
    username: str,
    password: str,
    limiter: LoginRateLimiter,
    client_ip: str,
) -> User:
    key = f"{client_ip}|{username.lower()}"
    if limiter.is_blocked(key):
        raise TooManyAttemptsError

    user = await db.scalar(select(User).where(func.lower(User.username) == username.lower()))
    password_hash = user.password_hash if user else DUMMY_HASH
    password_ok = await asyncio.to_thread(verify_password, password_hash, password)
    if user is None or not password_ok:
        limiter.record_failure(key)
        raise InvalidCredentialsError

    limiter.reset(key)
    return user


async def create_session(db: AsyncSession, user: User, ttl: timedelta) -> str:
    token = generate_token()
    db.add(
        UserSession(
            user_id=user.id,
            token_hash=hash_token(token),
            expires_at=datetime.now(UTC) + ttl,
        )
    )
    await db.commit()
    return token


async def get_user_by_token(db: AsyncSession, token: str) -> User | None:
    return await db.scalar(
        select(User)
        .join(UserSession, UserSession.user_id == User.id)
        .where(UserSession.token_hash == hash_token(token), UserSession.expires_at > func.now())
    )


async def delete_session(db: AsyncSession, token: str) -> None:
    await db.execute(delete(UserSession).where(UserSession.token_hash == hash_token(token)))
    await db.commit()
