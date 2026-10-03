import asyncio
from typing import Any

import httpx2 as httpx
import pytest
from pydantic import BaseModel, SecretStr

from app.config import Settings
from app.llm import LLMError, LLMOutputError, create_provider
from app.llm.gemini import BATCH_SIZE, GeminiProvider
from app.models.resume import EMBEDDING_DIM
from tests.fake_server import Handler, Server


class Verdict(BaseModel):
    score: int


def gemini(handler: Handler) -> GeminiProvider:
    return GeminiProvider(
        "test-key",
        "gemini-3.5-flash-lite",
        "gemini-embedding-2",
        transport=httpx.MockTransport(handler),
    )


def text_reply(*parts: dict[str, Any], **usage: int) -> dict[str, Any]:
    return {
        "candidates": [{"content": {"role": "model", "parts": list(parts)}}],
        "usageMetadata": usage,
    }


def embeddings_for(body: dict[str, Any]) -> dict[str, Any]:
    """One distinct vector per text, so order can be checked."""
    return {
        "embeddings": [
            {"values": [float(i)] * EMBEDDING_DIM} for i in range(len(body["requests"]))
        ]
    }


def test_completes_json_with_the_schema() -> None:
    server = Server(
        text_reply(
            {"text": '{"score": 64}'}, promptTokenCount=120, candidatesTokenCount=8
        )
    )
    provider = gemini(server)

    completion = asyncio.run(provider.complete_json("Score it", Verdict))

    assert completion.value == Verdict(score=64)
    assert (completion.model, completion.tokens_in, completion.tokens_out) == (
        "gemini-3.5-flash-lite",
        120,
        8,
    )
    [request] = server.requests
    assert request.url.path == ("/v1beta/models/gemini-3.5-flash-lite:generateContent")
    assert request.headers["x-goog-api-key"] == "test-key"
    [sent] = server.bodies
    assert sent["contents"] == [{"role": "user", "parts": [{"text": "Score it"}]}]
    config = sent["generationConfig"]
    assert config["responseMimeType"] == "application/json"
    assert config["responseJsonSchema"]["properties"] == {
        "score": {"title": "Score", "type": "integer"}
    }
    assert config["temperature"] == 0
    asyncio.run(provider.aclose())


def test_skips_thoughts_and_counts_them_as_output() -> None:
    provider = gemini(
        Server(
            text_reply(
                {"text": "Weighing the skills", "thought": True},
                {"text": '{"score": '},
                {"text": "51}"},
                candidatesTokenCount=8,
                thoughtsTokenCount=30,
            )
        )
    )

    completion = asyncio.run(provider.complete_json("Score it", Verdict))

    assert completion.value == Verdict(score=51)
    assert (completion.tokens_in, completion.tokens_out) == (0, 38)


def test_a_blocked_prompt_is_an_error() -> None:
    provider = gemini(Server({"promptFeedback": {"blockReason": "SAFETY"}}))

    with pytest.raises(LLMError, match="no text.*SAFETY"):
        asyncio.run(provider.complete_json("Score it", Verdict))


def test_output_off_the_schema_is_an_output_error() -> None:
    provider = gemini(Server(text_reply({"text": '{"score": "high"}'})))

    with pytest.raises(LLMOutputError):
        asyncio.run(provider.complete_json("Score it", Verdict))


@pytest.mark.parametrize(
    ("purpose", "text"),
    [
        ("document", "title: none | text: Built APIs"),
        ("query", "task: search result | query: Built APIs"),
    ],
)
def test_embeds_with_the_task_in_the_text(purpose: str, text: str) -> None:
    server = Server(embeddings_for)
    provider = gemini(server)

    vectors = asyncio.run(provider.embed(["Built APIs"], purpose))  # type: ignore[arg-type]

    assert len(vectors) == 1
    [request] = server.requests
    assert request.url.path == "/v1beta/models/gemini-embedding-2:batchEmbedContents"
    assert server.bodies == [
        {
            "requests": [
                {
                    "model": "models/gemini-embedding-2",
                    "content": {"parts": [{"text": text}]},
                    "outputDimensionality": EMBEDDING_DIM,
                }
            ]
        }
    ]


def test_embeds_in_batches_and_keeps_the_order() -> None:
    server = Server(embeddings_for)
    provider = gemini(server)

    vectors = asyncio.run(provider.embed([f"chunk {i}" for i in range(BATCH_SIZE + 1)]))

    assert [len(body["requests"]) for body in server.bodies] == [BATCH_SIZE, 1]
    assert len(vectors) == BATCH_SIZE + 1
    assert vectors[BATCH_SIZE - 1][0] == BATCH_SIZE - 1
    assert vectors[BATCH_SIZE][0] == 0  # the first of the second batch


def test_embedding_nothing_sends_nothing() -> None:
    server = Server(embeddings_for)

    assert asyncio.run(gemini(server).embed([])) == []
    assert server.requests == []


def test_a_reply_without_embeddings_is_an_error() -> None:
    provider = gemini(Server({"error": {"message": "quota"}}))

    with pytest.raises(LLMError, match="no embeddings"):
        asyncio.run(provider.embed(["one"]))


def test_full_size_embeddings_are_an_error() -> None:
    # What a model that ignored outputDimensionality would send.
    provider = gemini(Server({"embeddings": [{"values": [0.1] * 3072}]}))

    with pytest.raises(LLMError, match="doesn't match the database"):
        asyncio.run(provider.embed(["one"]))


def test_settings_choose_gemini() -> None:
    provider = create_provider(
        Settings(llm_provider="gemini", gemini_api_key=SecretStr("key"))
    )

    assert isinstance(provider, GeminiProvider)
    assert provider.chat_model == "gemini-3.5-flash-lite"
    assert provider.embed_model == "gemini-embedding-2"


def test_gemini_needs_a_key() -> None:
    with pytest.raises(ValueError, match="GEMINI_API_KEY must be set"):
        create_provider(Settings(llm_provider="gemini", gemini_api_key=SecretStr("")))
