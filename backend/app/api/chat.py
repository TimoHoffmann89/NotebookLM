import uuid

from fastapi import APIRouter, HTTPException, status

from app.api.deps import CurrentUser, DbDep, LLMDep, SettingsDep
from app.api.schemas import ChatMessageOut, ChatRequest, ChatTurnOut
from app.services import chat
from app.services.embeddings import EmbeddingUnavailableError
from app.services.llm import LLMUnavailableError

router = APIRouter(prefix="/notebooks/{notebook_id}/chat", tags=["chat"])


@router.get("")
async def list_messages(
    notebook_id: uuid.UUID, user: CurrentUser, db: DbDep
) -> list[ChatMessageOut]:
    messages = await chat.list_messages(db, user.id, notebook_id)
    if messages is None:
        raise _not_found()
    return [ChatMessageOut.model_validate(message) for message in messages]


@router.post("", response_model=ChatTurnOut, status_code=status.HTTP_201_CREATED)
async def ask_question(
    notebook_id: uuid.UUID,
    body: ChatRequest,
    user: CurrentUser,
    db: DbDep,
    settings: SettingsDep,
    llm: LLMDep,
) -> ChatTurnOut:
    try:
        turn = await chat.ask(db, user.id, notebook_id, body.question, settings, llm)
    except EmbeddingUnavailableError as exc:
        raise HTTPException(
            status_code=503, detail="Die Suche ist derzeit nicht verfügbar."
        ) from exc
    except LLMUnavailableError as exc:
        raise HTTPException(
            status_code=503, detail="Das Sprachmodell ist derzeit nicht verfügbar."
        ) from exc
    if turn is None:
        raise _not_found()
    return ChatTurnOut(
        user_message=ChatMessageOut.model_validate(turn[0]),
        assistant_message=ChatMessageOut.model_validate(turn[1]),
    )


def _not_found() -> HTTPException:
    return HTTPException(status_code=404, detail="Notebook nicht gefunden.")
