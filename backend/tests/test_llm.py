import json
from collections.abc import Callable

import httpx
import pytest
from pydantic import SecretStr

from app.core.config import Settings
from app.services import llm


async def test_openai_compatible_client_posts_configured_request_without_network(
    monkeypatch: pytest.MonkeyPatch, settings: Settings
) -> None:
    request_data: dict[str, object] = {}

    def handle_request(request: httpx.Request) -> httpx.Response:
        request_data["url"] = str(request.url)
        request_data["authorization"] = request.headers.get("authorization")
        request_data["body"] = json.loads(request.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": "Answer [1]"}}]})

    real_client: Callable[..., httpx.AsyncClient] = httpx.AsyncClient
    transport = httpx.MockTransport(handle_request)
    monkeypatch.setattr(
        llm.httpx,
        "AsyncClient",
        lambda **kwargs: real_client(transport=transport, **kwargs),
    )
    configured = settings.model_copy(
        update={
            "llm_base_url": "http://llm.test/v1",
            "llm_model": "local-model",
            "llm_api_key": SecretStr("test-token"),
            "llm_max_tokens": 128,
        }
    )
    client = llm.OpenAICompatibleClient(configured)

    result = await client.complete([{"role": "user", "content": "Question"}])

    assert result == "Answer [1]"
    assert request_data == {
        "url": "http://llm.test/v1/chat/completions",
        "authorization": "Bearer test-token",
        "body": {
            "model": "local-model",
            "messages": [{"role": "user", "content": "Question"}],
            "max_tokens": 128,
            "reasoning_effort": "none",
        },
    }


async def test_openai_compatible_client_requires_endpoint(settings: Settings) -> None:
    client = llm.OpenAICompatibleClient(settings)

    with pytest.raises(llm.LLMUnavailableError, match="nicht konfiguriert"):
        await client.complete([{"role": "user", "content": "Question"}])
