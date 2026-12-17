from collections.abc import Callable

import pymupdf
from fastapi import FastAPI
from httpx import AsyncClient

from app.core.config import Settings
from app.services.chat import NO_MATCH_ANSWER

PASSWORD = "a-long-password"


def create_pdf(text: str) -> bytes:
    document = pymupdf.open()
    document.new_page().insert_text((72, 72), text)
    return document.tobytes()


async def setup_notebook(client: AsyncClient, username: str = "alice") -> str:
    await client.post("/api/auth/register", json={"username": username, "password": PASSWORD})
    response = await client.post("/api/notebooks", json={"title": "Research"})
    assert response.status_code == 201
    return response.json()["id"]


async def upload_source(client: AsyncClient, notebook_id: str) -> None:
    response = await client.post(
        f"/api/notebooks/{notebook_id}/sources",
        params={"filename": "research.pdf"},
        content=create_pdf("The report states that the research project starts in June."),
        headers={"content-type": "application/pdf"},
    )
    assert response.status_code == 202
    sources = (await client.get(f"/api/notebooks/{notebook_id}/sources")).json()
    assert sources[0]["status"] == "ready"


async def test_chat_answers_with_verified_citation_and_stores_history(
    client: AsyncClient, app: FastAPI
) -> None:
    notebook_id = await setup_notebook(client)
    await upload_source(client, notebook_id)

    response = await client.post(
        f"/api/notebooks/{notebook_id}/chat", json={"question": "When does the project start?"}
    )

    assert response.status_code == 201
    turn = response.json()
    assistant = turn["assistant_message"]
    assert assistant["content"] == "Antwort aus den Quellen [1]."
    assert assistant["citations"][0]["filename"] == "research.pdf"
    assert assistant["citations"][0]["page_number"] == 1
    assert (await client.get(f"/api/notebooks/{notebook_id}/chat")).json() == [
        turn["user_message"],
        assistant,
    ]
    assert len(app.state.llm_client.calls) == 1


async def test_below_threshold_does_not_call_answer_llm(
    client: AsyncClient,
    make_app: Callable[[Settings], FastAPI],
    settings: Settings,
    new_client: Callable[..., AsyncClient],
) -> None:
    app = make_app(settings.model_copy(update={"retrieval_score_threshold": 0.99}))
    user = new_client(target=app)
    notebook_id = await setup_notebook(user)
    await upload_source(user, notebook_id)

    response = await user.post(
        f"/api/notebooks/{notebook_id}/chat", json={"question": "An unrelated question"}
    )

    assert response.status_code == 201
    assert response.json()["assistant_message"]["content"] == NO_MATCH_ANSWER
    assert app.state.llm_client.calls == []


async def test_follow_up_is_rewritten_and_notebook_access_is_owner_scoped(
    client: AsyncClient, new_client: Callable[..., AsyncClient], app: FastAPI
) -> None:
    notebook_id = await setup_notebook(client)
    await upload_source(client, notebook_id)
    await client.post(f"/api/notebooks/{notebook_id}/chat", json={"question": "When?"})
    follow_up = await client.post(
        f"/api/notebooks/{notebook_id}/chat", json={"question": "And what about that?"}
    )

    assert follow_up.status_code == 201
    assert len(app.state.llm_client.calls) == 3
    assert "eigenständige Suchfrage" in app.state.llm_client.calls[1][0]["content"]

    other_user = new_client()
    await setup_notebook(other_user, "bob")
    assert (await other_user.get(f"/api/notebooks/{notebook_id}/chat")).status_code == 404
    assert (
        await other_user.post(f"/api/notebooks/{notebook_id}/chat", json={"question": "Private?"})
    ).status_code == 404


async def test_chat_requires_authentication_and_valid_question(client: AsyncClient) -> None:
    notebook_id = "00000000-0000-0000-0000-000000000001"

    assert (await client.get(f"/api/notebooks/{notebook_id}/chat")).status_code == 401
    await client.post("/api/auth/register", json={"username": "alice", "password": PASSWORD})
    assert (
        await client.post(f"/api/notebooks/{notebook_id}/chat", json={"question": " "})
    ).status_code == 422
