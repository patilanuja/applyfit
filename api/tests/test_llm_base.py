import pytest
from pydantic import BaseModel

from app.llm.base import (
    LLMError,
    LLMOutputError,
    check_embeddings,
    json_schema,
    parse_output,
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
