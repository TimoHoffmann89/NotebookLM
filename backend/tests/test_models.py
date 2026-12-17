import asyncio

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User, UserSession


async def test_migrations_roundtrip(migrated_database: None, alembic_config: Config) -> None:
    await asyncio.to_thread(command.downgrade, alembic_config, "base")
    await asyncio.to_thread(command.upgrade, alembic_config, "head")


async def test_username_is_unique_case_insensitively(db_session: AsyncSession) -> None:
    db_session.add(User(username="Alice", password_hash="x"))
    await db_session.flush()

    db_session.add(User(username="alice", password_hash="y"))
    with pytest.raises(IntegrityError):
        await db_session.flush()


async def test_deleting_user_removes_sessions(db_session: AsyncSession) -> None:
    user = User(username="bob", password_hash="x")
    db_session.add(user)
    await db_session.flush()
    db_session.add(UserSession(user_id=user.id, token_hash="a" * 64, expires_at=func.now()))
    await db_session.flush()

    await db_session.delete(user)
    await db_session.flush()

    remaining = await db_session.scalars(select(UserSession))
    assert remaining.all() == []
