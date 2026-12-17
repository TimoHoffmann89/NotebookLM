from datetime import timedelta

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_token
from app.models import UserSession
from app.services import auth
from app.services.rate_limit import LoginRateLimiter

TTL = timedelta(days=14)


def make_limiter() -> LoginRateLimiter:
    return LoginRateLimiter(max_attempts=3, window_seconds=60)


async def test_register_stores_argon2id_hash(db_session: AsyncSession) -> None:
    user = await auth.register_user(db_session, "alice", "a-long-password")

    assert user.password_hash.startswith("$argon2id$")
    assert user.password_hash != "a-long-password"


async def test_register_rejects_duplicate_username_in_any_case(db_session: AsyncSession) -> None:
    await auth.register_user(db_session, "Alice", "a-long-password")

    with pytest.raises(auth.UsernameTakenError):
        await auth.register_user(db_session, "alice", "another-long-password")


async def test_authenticate_succeeds_case_insensitively(db_session: AsyncSession) -> None:
    created = await auth.register_user(db_session, "Alice", "a-long-password")

    user = await auth.authenticate(
        db_session, "ALICE", "a-long-password", make_limiter(), "1.2.3.4"
    )

    assert user.id == created.id


async def test_wrong_password_and_unknown_user_raise_the_same_error(
    db_session: AsyncSession,
) -> None:
    await auth.register_user(db_session, "alice", "a-long-password")
    limiter = make_limiter()

    with pytest.raises(auth.InvalidCredentialsError):
        await auth.authenticate(db_session, "alice", "wrong-password", limiter, "1.2.3.4")
    with pytest.raises(auth.InvalidCredentialsError):
        await auth.authenticate(db_session, "nobody", "wrong-password", limiter, "1.2.3.4")


async def test_authenticate_blocks_after_too_many_failures(db_session: AsyncSession) -> None:
    await auth.register_user(db_session, "alice", "a-long-password")
    limiter = make_limiter()
    for _ in range(3):
        with pytest.raises(auth.InvalidCredentialsError):
            await auth.authenticate(db_session, "alice", "wrong-password", limiter, "1.2.3.4")

    with pytest.raises(auth.TooManyAttemptsError):
        await auth.authenticate(db_session, "alice", "a-long-password", limiter, "1.2.3.4")

    user = await auth.authenticate(db_session, "alice", "a-long-password", limiter, "5.6.7.8")
    assert user.username == "alice"


async def test_session_token_resolves_only_its_own_user(db_session: AsyncSession) -> None:
    alice = await auth.register_user(db_session, "alice", "a-long-password")
    bob = await auth.register_user(db_session, "bob", "another-long-password")

    alice_token = await auth.create_session(db_session, alice, TTL)
    bob_token = await auth.create_session(db_session, bob, TTL)

    assert (await auth.get_user_by_token(db_session, alice_token)).id == alice.id
    assert (await auth.get_user_by_token(db_session, bob_token)).id == bob.id
    assert await auth.get_user_by_token(db_session, "forged-token") is None


async def test_only_token_hash_is_stored(db_session: AsyncSession) -> None:
    user = await auth.register_user(db_session, "alice", "a-long-password")

    token = await auth.create_session(db_session, user, TTL)

    stored = (await db_session.scalars(select(UserSession.token_hash))).all()
    assert stored == [hash_token(token)]
    assert token not in stored


async def test_expired_session_is_rejected(db_session: AsyncSession) -> None:
    user = await auth.register_user(db_session, "alice", "a-long-password")
    token = await auth.create_session(db_session, user, TTL)
    await db_session.execute(
        update(UserSession).values(expires_at=func.now() - timedelta(minutes=1))
    )
    await db_session.commit()

    assert await auth.get_user_by_token(db_session, token) is None


async def test_delete_session_removes_only_that_session(db_session: AsyncSession) -> None:
    user = await auth.register_user(db_session, "alice", "a-long-password")
    first = await auth.create_session(db_session, user, TTL)
    second = await auth.create_session(db_session, user, TTL)

    await auth.delete_session(db_session, first)

    assert await auth.get_user_by_token(db_session, first) is None
    assert await auth.get_user_by_token(db_session, second) is not None
