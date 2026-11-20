import asyncio

import httpx2 as httpx
import pytest
from pydantic import BaseModel

from app.llm.base import (
    LLMError,
    LLMOutputError,
    check_embeddings,
    json_schema,
    parse_completion,
    parse_output,
    post_json,
)
from app.models.resume import EMBEDDING_DIM


class Skill(BaseModel):
    name: str
    evidence: str


class Verdict(BaseModel):
    score: int
    matched: list[Skill]
    best: Skill | None = None


def test_parses_a_reply() -> None:
    verdict = parse_output('{"score": 80, "matched": []}', Verdict)

    assert verdict == Verdict(score=80, matched=[])


def test_parses_a_reply_in_a_code_fence() -> None:
    reply = '```json\n{"score": 80, "matched": []}\n```'

    assert parse_output(reply, Verdict).score == 80


@pytest.mark.parametrize("reply", ["not json", '{"score": "high"}', ""])
def test_keeps_a_reply_that_does_not_match(reply: str) -> None:
    with pytest.raises(LLMOutputError, match="didn't match Verdict") as caught:
        parse_output(reply, Verdict)

    assert caught.value.output == reply


def test_an_invalid_reply_keeps_its_usage() -> None:
    with pytest.raises(LLMOutputError) as caught:
        parse_completion("not json", Verdict, "m", tokens_in=10, tokens_out=2)

    assert (caught.value.model, caught.value.tokens_in, caught.value.tokens_out) == (
        "m",
        10,
        2,
    )


def test_json_schema_inlines_references() -> None:
    schema = json_schema(Verdict)

    assert "$defs" not in schema
    assert "$ref" not in str(schema)
    item = schema["properties"]["matched"]["items"]
    assert item["properties"]["evidence"] == {"title": "Evidence", "type": "string"}
    # A reference inside anyOf is inlined too.
    assert {"type": "null"} in schema["properties"]["best"]["anyOf"]


def test_check_embeddings_accepts_the_right_shape() -> None:
    vectors = [[0.1] * EMBEDDING_DIM, [0.2] * EMBEDDING_DIM]

    assert check_embeddings(vectors, 2) == vectors


def test_check_embeddings_refuses_a_wrong_count() -> None:
    with pytest.raises(LLMError, match="Expected 2 embeddings, got 1"):
        check_embeddings([[0.1] * EMBEDDING_DIM], 2)


def test_check_embeddings_refuses_a_wrong_size() -> None:
    with pytest.raises(LLMError, match="doesn't match the database"):
        check_embeddings([[0.1] * 1024], 1)


def post_through(statuses: list[int]) -> tuple[list[int], object]:
    """POST once to a server that answers with each status in turn."""
    seen: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        status = statuses[len(seen)]
        seen.append(status)
        return httpx.Response(status, json={"ok": status})

    async def post() -> object:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            return await post_json(http, "Test", "https://llm.test/", {})

    return seen, asyncio.run(post())


@pytest.fixture
def no_retry_wait(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.llm.base.RETRY_DELAYS", (0.0, 0.0))


@pytest.mark.usefixtures("no_retry_wait")
def test_a_busy_provider_is_asked_again() -> None:
    seen, reply = post_through([503, 429, 200])

    assert seen == [503, 429, 200]
    assert reply == {"ok": 200}


@pytest.mark.usefixtures("no_retry_wait")
def test_a_provider_busy_every_time_is_an_error() -> None:
    with pytest.raises(LLMError, match="HTTP 503"):
        post_through([503, 503, 503, 200])


@pytest.mark.usefixtures("no_retry_wait")
def test_a_refused_request_is_not_retried() -> None:
    with pytest.raises(LLMError, match="HTTP 400"):
        post_through([400, 200])
