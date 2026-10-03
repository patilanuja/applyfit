import asyncio
import json
from collections.abc import Callable
from typing import Any

import httpx2 as httpx
import pytest
from pydantic import BaseModel

from app.config import Settings
from app.llm import LLMError, LLMOutputError, create_provider
from app.llm.ollama import OllamaProvider
from app.models.resume import EMBEDDING_DIM

Handler = Callable[[httpx.Request], httpx.Response]


class Verdict(BaseModel):
    score: int


class Server:
    """A fake Ollama that records each request body and replies with `body`."""

    def __init__(self, body: Any) -> None:
        self.body = body
        self.requests: list[dict[str, Any]] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(json.loads(request.content))
        return httpx.Response(200, json=self.body)


def ollama(handler: Handler) -> OllamaProvider:
    return OllamaProvider(
        "http://ollama.test",
        "llama3.2:3b",
        "nomic-embed-text",
        transport=httpx.MockTransport(handler),
    )


def test_completes_json_with_the_schema() -> None:
    server = Server(
        {
            "message": {"role": "assistant", "content": '{"score": 72}'},
            "prompt_eval_count": 40,
            "eval_count": 9,
        }
    )
    provider = ollama(server)

    completion = asyncio.run(provider.complete_json("Score it", Verdict))

    assert completion.value == Verdict(score=72)
    assert (completion.model, completion.tokens_in, completion.tokens_out) == (
        "llama3.2:3b",
        40,
        9,
    )
    [sent] = server.requests
    assert sent["model"] == "llama3.2:3b"
    assert sent["messages"] == [{"role": "user", "content": "Score it"}]
    assert sent["format"]["properties"] == {
        "score": {"title": "Score", "type": "integer"}
    }
    assert sent["stream"] is False
    assert sent["options"] == {"temperature": 0}
    asyncio.run(provider.aclose())


def test_missing_token_counts_are_zero() -> None:
    provider = ollama(Server({"message": {"content": '{"score": 1}'}}))

    completion = asyncio.run(provider.complete_json("Score it", Verdict))

    assert (completion.tokens_in, completion.tokens_out) == (0, 0)


def test_a_reply_without_a_message_is_an_error() -> None:
    provider = ollama(Server({"error": "model is loading"}))

    with pytest.raises(LLMError, match="no message"):
        asyncio.run(provider.complete_json("Score it", Verdict))


def test_output_off_the_schema_is_an_output_error() -> None:
    provider = ollama(Server({"message": {"content": '{"score": "high"}'}}))

    with pytest.raises(LLMOutputError):
        asyncio.run(provider.complete_json("Score it", Verdict))


@pytest.mark.parametrize(
    ("purpose", "prefix"),
    [("document", "search_document: "), ("query", "search_query: ")],
)
def test_embeds_with_the_task_prefix(purpose: str, prefix: str) -> None:
    vectors = [[0.1] * EMBEDDING_DIM, [0.2] * EMBEDDING_DIM]
    server = Server({"embeddings": vectors})
    provider = ollama(server)

    result = asyncio.run(provider.embed(["one", "two"], purpose))  # type: ignore[arg-type]

    assert result == vectors
    [sent] = server.requests
    assert sent == {
        "model": "nomic-embed-text",
        "input": [prefix + "one", prefix + "two"],
    }


def test_embedding_nothing_sends_nothing() -> None:
    server = Server({"embeddings": []})
    provider = ollama(server)

    assert asyncio.run(provider.embed([])) == []
    assert server.requests == []


def test_a_reply_without_embeddings_is_an_error() -> None:
    provider = ollama(Server({"error": "model not found"}))

    with pytest.raises(LLMError, match="no embeddings"):
        asyncio.run(provider.embed(["one"]))


def test_embeddings_of_the_wrong_size_are_an_error() -> None:
    provider = ollama(Server({"embeddings": [[0.1] * 384]}))

    with pytest.raises(LLMError, match="doesn't match the database"):
        asyncio.run(provider.embed(["one"]))


def test_an_http_error_names_the_status() -> None:
    provider = ollama(lambda _: httpx.Response(404, text='model "x" not found'))

    with pytest.raises(LLMError, match='HTTP 404: model "x" not found'):
        asyncio.run(provider.embed(["one"]))


def test_no_response_is_an_error() -> None:
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Connection refused", request=request)

    provider = ollama(refuse)

    with pytest.raises(LLMError, match="Ollama didn't respond"):
        asyncio.run(provider.complete_json("Score it", Verdict))


def test_a_reply_that_is_not_json_is_an_error() -> None:
    provider = ollama(lambda _: httpx.Response(200, text="<html>proxy</html>"))

    with pytest.raises(LLMError, match="other than JSON"):
        asyncio.run(provider.complete_json("Score it", Verdict))


def test_settings_choose_ollama() -> None:
    provider = create_provider(
        Settings(
            ollama_base_url="http://ollama.test",
            ollama_chat_model="qwen3:4b",
            ollama_embed_model="nomic-embed-text",
        )
    )

    assert isinstance(provider, OllamaProvider)
    assert provider.chat_model == "qwen3:4b"
    asyncio.run(provider.aclose())
