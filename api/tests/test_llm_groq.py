import asyncio

import httpx2 as httpx
import pytest
from pydantic import BaseModel, SecretStr

from app.config import Settings
from app.llm import (
    Completion,
    LLMError,
    LLMOutputError,
    LLMProvider,
    Purpose,
    create_provider,
)
from app.llm.gemini import GeminiProvider
from app.llm.groq import GroqProvider
from tests.fake_server import Handler, Server


class Verdict(BaseModel):
    score: int


class Embedder(LLMProvider):
    """Stands in for the provider Groq hands embeddings to."""

    name = "embedder"

    def __init__(self) -> None:
        self.calls: list[tuple[list[str], Purpose]] = []
        self.closed = False

    async def complete_json[T: BaseModel](
        self, prompt: str, schema: type[T]
    ) -> Completion[T]:
        raise AssertionError("Groq answers prompts itself")

    async def embed(
        self, texts: list[str], purpose: Purpose = "document"
    ) -> list[list[float]]:
        self.calls.append((texts, purpose))
        return [[0.5]] * len(texts)

    async def aclose(self) -> None:
        self.closed = True


def groq(handler: Handler, embedder: LLMProvider | None = None) -> GroqProvider:
    return GroqProvider(
        "test-key",
        "openai/gpt-oss-120b",
        embedder or Embedder(),
        transport=httpx.MockTransport(handler),
    )


def chat_reply(content: str) -> dict[str, object]:
    return {
        "choices": [{"message": {"role": "assistant", "content": content}}],
        "usage": {"prompt_tokens": 210, "completion_tokens": 35},
    }


def test_completes_json_with_the_schema() -> None:
    server = Server(chat_reply('{"score": 77}'))
    provider = groq(server)

    completion = asyncio.run(provider.complete_json("Score it", Verdict))

    assert completion.value == Verdict(score=77)
    assert (completion.model, completion.tokens_in, completion.tokens_out) == (
        "openai/gpt-oss-120b",
        210,
        35,
    )
    [request] = server.requests
    assert request.url == "https://api.groq.com/openai/v1/chat/completions"
    assert request.headers["authorization"] == "Bearer test-key"
    [sent] = server.bodies
    assert sent["model"] == "openai/gpt-oss-120b"
    assert sent["messages"] == [{"role": "user", "content": "Score it"}]
    assert sent["temperature"] == 0
    response_format = sent["response_format"]
    assert response_format["type"] == "json_schema"
    assert response_format["json_schema"]["name"] == "Verdict"
    assert response_format["json_schema"]["strict"] is False
    assert response_format["json_schema"]["schema"]["required"] == ["score"]


def test_missing_usage_counts_zero() -> None:
    provider = groq(Server({"choices": [{"message": {"content": '{"score": 1}'}}]}))

    completion = asyncio.run(provider.complete_json("Score it", Verdict))

    assert (completion.tokens_in, completion.tokens_out) == (0, 0)


@pytest.mark.parametrize(
    "reply",
    [
        {"choices": []},
        {"choices": [{"message": {"content": None}, "finish_reason": "length"}]},
    ],
)
def test_a_reply_without_content_is_an_error(reply: dict[str, object]) -> None:
    provider = groq(Server(reply))

    with pytest.raises(LLMError, match="no message"):
        asyncio.run(provider.complete_json("Score it", Verdict))


def test_output_off_the_schema_is_an_output_error() -> None:
    provider = groq(Server(chat_reply("not json")))

    with pytest.raises(LLMOutputError):
        asyncio.run(provider.complete_json("Score it", Verdict))


def test_embeddings_come_from_the_embedder() -> None:
    server = Server(chat_reply("{}"))
    embedder = Embedder()
    provider = groq(server, embedder)

    vectors = asyncio.run(provider.embed(["one", "two"], "query"))

    assert vectors == [[0.5], [0.5]]
    assert embedder.calls == [(["one", "two"], "query")]
    assert server.requests == []


def test_closing_closes_the_embedder() -> None:
    embedder = Embedder()

    asyncio.run(groq(Server({}), embedder).aclose())

    assert embedder.closed


def test_settings_choose_groq_with_gemini_embeddings() -> None:
    provider = create_provider(
        Settings(
            llm_provider="groq",
            groq_api_key=SecretStr("groq-key"),
            gemini_api_key=SecretStr("gemini-key"),
        )
    )

    assert isinstance(provider, GroqProvider)
    assert provider.chat_model == "openai/gpt-oss-120b"
    assert isinstance(provider.embedder, GeminiProvider)


@pytest.mark.parametrize(
    ("groq_key", "gemini_key", "missing"),
    [("", "gemini-key", "GROQ_API_KEY"), ("groq-key", "", "GEMINI_API_KEY")],
)
def test_groq_needs_both_keys(groq_key: str, gemini_key: str, missing: str) -> None:
    settings = Settings(
        llm_provider="groq",
        groq_api_key=SecretStr(groq_key),
        gemini_api_key=SecretStr(gemini_key),
    )

    with pytest.raises(ValueError, match=f"{missing} must be set .*=groq"):
        create_provider(settings)
