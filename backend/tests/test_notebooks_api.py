from collections.abc import Callable

import pytest
from httpx import AsyncClient, Response

from app.api.schemas import NotebookOut


async def create_notebook(client: AsyncClient, title: str = "Research") -> Response:
    return await client.post("/api/notebooks", json={"title": title})


async def test_notebook_crud(client: AsyncClient) -> None:
    assert (await client.get("/api/notebooks")).status_code == 401
    await client.post(
        "/api/auth/register", json={"username": "alice", "password": "a-long-password"}
    )

    created = await create_notebook(client, "  Research notes  ")
    assert created.status_code == 201
    item = NotebookOut.model_validate(created.json())
    assert item.title == "Research notes"
    assert item.created_at is not None
    assert item.updated_at is not None

    listed = await client.get("/api/notebooks")
    assert [entry["id"] for entry in listed.json()] == [str(item.id)]

    fetched = await client.get(f"/api/notebooks/{item.id}")
    assert fetched.status_code == 200
    assert fetched.json()["title"] == "Research notes"

    renamed = await client.patch(f"/api/notebooks/{item.id}", json={"title": "Updated notes"})
    assert renamed.status_code == 200
    assert renamed.json()["title"] == "Updated notes"

    deleted = await client.delete(f"/api/notebooks/{item.id}")
    assert deleted.status_code == 204
    assert (await client.get(f"/api/notebooks/{item.id}")).status_code == 404
    assert (await client.get("/api/notebooks")).json() == []


async def test_notebook_endpoints_require_authentication(client: AsyncClient) -> None:
    assert (await client.get("/api/notebooks")).status_code == 401
    assert (await create_notebook(client)).status_code == 401


@pytest.mark.parametrize("title", ["", "   ", "x" * 121])
async def test_notebook_title_is_validated(client: AsyncClient, title: str) -> None:
    await client.post(
        "/api/auth/register", json={"username": "alice", "password": "a-long-password"}
    )

    response = await create_notebook(client, title)

    assert response.status_code == 422
    assert response.json() == {"detail": "Ungültige Eingabe."}


async def test_notebooks_are_isolated_by_owner(
    client: AsyncClient, new_client: Callable[..., AsyncClient]
) -> None:
    await client.post(
        "/api/auth/register", json={"username": "alice", "password": "a-long-password"}
    )
    created = await create_notebook(client, "Private notebook")
    notebook_id = created.json()["id"]

    other_user = new_client()
    await other_user.post(
        "/api/auth/register", json={"username": "bob", "password": "a-long-password"}
    )

    assert (await other_user.get("/api/notebooks")).json() == []
    assert (await other_user.get(f"/api/notebooks/{notebook_id}")).status_code == 404
    assert (
        await other_user.patch(f"/api/notebooks/{notebook_id}", json={"title": "Stolen"})
    ).status_code == 404
    assert (await other_user.delete(f"/api/notebooks/{notebook_id}")).status_code == 404
    assert (await client.get(f"/api/notebooks/{notebook_id}")).json()["title"] == "Private notebook"
