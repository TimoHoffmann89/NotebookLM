from collections.abc import Callable

import pytest
from fastapi import FastAPI
from httpx import AsyncClient, Response
from sqlalchemy import func, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models import UserSession

PASSWORD = "a-long-password"


async def register(
    client: AsyncClient, username: str = "alice", password: str = PASSWORD
) -> Response:
    return await client.post(
        "/api/auth/register", json={"username": username, "password": password}
    )


async def login(client: AsyncClient, username: str = "alice", password: str = PASSWORD) -> Response:
    return await client.post("/api/auth/login", json={"username": username, "password": password})


async def test_register_creates_user_and_sets_secure_cookie(client: AsyncClient) -> None:
    response = await register(client)

    assert response.status_code == 201
    assert response.json()["username"] == "alice"
    assert "password" not in response.text
    cookie = response.headers["set-cookie"].lower()
    assert cookie.startswith("session=")
    assert "httponly" in cookie
    assert "secure" in cookie
    assert "samesite=lax" in cookie
    assert (await client.get("/api/auth/me")).json()["username"] == "alice"


async def test_register_rejects_duplicate_username_in_other_case(client: AsyncClient) -> None:
    await register(client, "Alice")

    response = await register(client, "alice")

    assert response.status_code == 409


@pytest.mark.parametrize(
    ("username", "password"),
    [
        ("ab", PASSWORD),
        ("has space", PASSWORD),
        ("ümlaut", PASSWORD),
        ("a" * 33, PASSWORD),
        ("alice", "short"),
        ("alice", "x" * 129),
    ],
)
async def test_register_rejects_invalid_input(
    client: AsyncClient, username: str, password: str
) -> None:
    response = await register(client, username, password)

    assert response.status_code == 422
    assert response.json() == {"detail": "Ungültige Eingabe."}


async def test_register_can_be_disabled(
    make_app: Callable[[Settings], FastAPI],
    settings: Settings,
    new_client: Callable[..., AsyncClient],
) -> None:
    app = make_app(settings.model_copy(update={"registration_enabled": False}))

    response = await register(new_client(target=app))

    assert response.status_code == 403


async def test_login_success_sets_cookie(
    client: AsyncClient, new_client: Callable[..., AsyncClient]
) -> None:
    await register(client)
    other = new_client()

    response = await login(other)

    assert response.status_code == 200
    assert "session=" in response.headers["set-cookie"]
    assert (await other.get("/api/auth/me")).status_code == 200


async def test_wrong_password_and_unknown_user_look_identical(client: AsyncClient) -> None:
    await register(client)

    wrong_password = await login(client, "alice", "wrong-password")
    unknown_user = await login(client, "nobody", "wrong-password")

    assert wrong_password.status_code == unknown_user.status_code == 401
    assert wrong_password.json() == unknown_user.json()


async def test_login_is_rate_limited(client: AsyncClient) -> None:
    await register(client)
    for _ in range(3):
        assert (await login(client, "alice", "wrong-password")).status_code == 401

    blocked = await login(client, "alice", PASSWORD)
    other_user = await login(client, "nobody", "wrong-password")

    assert blocked.status_code == 429
    assert other_user.status_code == 401


async def test_me_requires_a_valid_session(client: AsyncClient) -> None:
    assert (await client.get("/api/auth/me")).status_code == 401

    client.cookies.set("session", "forged-token")
    assert (await client.get("/api/auth/me")).status_code == 401


async def test_expired_session_is_rejected(client: AsyncClient, db_session: AsyncSession) -> None:
    await register(client)
    await db_session.execute(update(UserSession).values(expires_at=func.now()))
    await db_session.commit()

    assert (await client.get("/api/auth/me")).status_code == 401


async def test_session_never_resolves_to_another_user(
    client: AsyncClient, new_client: Callable[..., AsyncClient]
) -> None:
    await register(client, "alice")
    bob = new_client()
    await register(bob, "bob")

    assert (await client.get("/api/auth/me")).json()["username"] == "alice"
    assert (await bob.get("/api/auth/me")).json()["username"] == "bob"


async def test_logout_ends_only_the_current_session(
    client: AsyncClient, new_client: Callable[..., AsyncClient]
) -> None:
    await register(client)
    second_device = new_client()
    await login(second_device)

    response = await client.post("/api/auth/logout")

    assert response.status_code == 204
    assert "max-age=0" in response.headers["set-cookie"].lower()
    assert (await client.get("/api/auth/me")).status_code == 401
    assert (await second_device.get("/api/auth/me")).status_code == 200


async def test_state_changing_request_with_foreign_origin_is_rejected(
    new_client: Callable[..., AsyncClient],
) -> None:
    response = await register(new_client(origin="https://evil.example"))

    assert response.status_code == 403


async def test_state_changing_request_without_origin_is_rejected(
    new_client: Callable[..., AsyncClient],
) -> None:
    response = await register(new_client(origin=None))

    assert response.status_code == 403


async def test_safe_requests_do_not_need_an_origin(
    new_client: Callable[..., AsyncClient],
) -> None:
    client = new_client(origin=None)

    assert (await client.get("/api/health")).status_code == 200
    assert (await client.get("/api/auth/me")).status_code == 401
