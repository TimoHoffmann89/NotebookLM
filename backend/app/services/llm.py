from collections.abc import Sequence
from typing import Protocol

import httpx
from pydantic import BaseModel, ValidationError

from app.core.config import Settings


class LLMClient(Protocol):
    async def complete(self, messages: Sequence[dict[str, str]]) -> str: ...


class LLMUnavailableError(Exception):
    pass


class _Message(BaseModel):
    content: str


class _Choice(BaseModel):
    message: _Message


class _CompletionResponse(BaseModel):
    choices: list[_Choice]


class OpenAICompatibleClient:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def complete(self, messages: Sequence[dict[str, str]]) -> str:
        settings = self._settings
        if not settings.llm_base_url or not settings.llm_model:
            raise LLMUnavailableError("Der Sprachmodell-Endpunkt ist nicht konfiguriert.")

        headers = {}
        if settings.llm_api_key:
            headers["Authorization"] = f"Bearer {settings.llm_api_key.get_secret_value()}"

        try:
            async with httpx.AsyncClient(timeout=settings.llm_timeout_seconds) as client:
                response = await client.post(
                    f"{settings.llm_base_url.rstrip('/')}/chat/completions",
                    headers=headers,
                    json={
                        "model": settings.llm_model,
                        "messages": list(messages),
                        "max_tokens": settings.llm_max_tokens,
                        "reasoning_effort": "none",
                    },
                )
                response.raise_for_status()
                completion = _CompletionResponse.model_validate_json(response.content)
        except (
            httpx.HTTPError,
            ValidationError,
            ValueError,
        ) as exc:
            raise LLMUnavailableError("Das Sprachmodell ist derzeit nicht erreichbar.") from exc

        if not completion.choices or not completion.choices[0].message.content.strip():
            raise LLMUnavailableError("Das Sprachmodell lieferte keine Antwort.")
        return completion.choices[0].message.content
