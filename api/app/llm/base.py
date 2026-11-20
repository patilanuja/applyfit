"""One interface for every LLM backend, so switching providers is a setting."""

import asyncio
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Literal

import httpx2 as httpx
from pydantic import BaseModel, ValidationError

from app.models.resume import EMBEDDING_DIM


class LLMError(Exception):
    """The provider failed: it was unreachable, refused the request or replied oddly."""


class LLMOutputError(LLMError):
    """The model's reply wasn't the JSON the schema asks for."""

    def __init__(self, message: str, output: str) -> None:
        super().__init__(message)
        # Kept so a retry can show the model what it got wrong.
        self.output = output
        # The reply's tokens were spent all the same; see parse_completion.
        self.model = ""
        self.tokens_in = 0
        self.tokens_out = 0


# Retrieval embeds the resume as documents and job requirements as queries;
# embedding models encode the two differently.
Purpose = Literal["document", "query"]


@dataclass(frozen=True)
class Completion[T: BaseModel]:
    value: T
    model: str
    tokens_in: int
    tokens_out: int


class LLMProvider(ABC):
    #: Recorded with each analysis and span, e.g. "ollama".
    name: str

    @abstractmethod
    async def complete_json[T: BaseModel](
        self, prompt: str, schema: type[T]
    ) -> Completion[T]:
        """Ask for a reply that matches `schema`, and parse it."""

    @abstractmethod
    async def embed(
        self, texts: list[str], purpose: Purpose = "document"
    ) -> list[list[float]]:
        """One vector of EMBEDDING_DIM numbers per text, in the same order."""

    @abstractmethod
    async def aclose(self) -> None:
        """Release connections; called when the app shuts down."""


def json_schema(schema: type[BaseModel]) -> dict[str, Any]:
    """The model's JSON Schema with its $defs inlined.

    Providers support different subsets of JSON Schema, and references are among
    the least supported parts.
    """
    full = schema.model_json_schema()
    defs = full.pop("$defs", {})

    def inline(node: Any) -> Any:
        if isinstance(node, dict):
            if "$ref" in node:
                return inline(defs[node["$ref"].rsplit("/", 1)[-1]])
            return {key: inline(value) for key, value in node.items()}
        if isinstance(node, list):
            return [inline(item) for item in node]
        return node

    result: dict[str, Any] = inline(full)
    return result


# Some models wrap JSON in a Markdown code fence despite being asked not to.
_FENCE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL)


def parse_output[T: BaseModel](output: str, schema: type[T]) -> T:
    fenced = _FENCE.match(output)
    try:
        return schema.model_validate_json(fenced.group(1) if fenced else output)
    except ValidationError as exc:
        raise LLMOutputError(
            f"The reply didn't match {schema.__name__}: {exc}", output
        ) from exc


def parse_completion[T: BaseModel](
    output: str, schema: type[T], model: str, tokens_in: int, tokens_out: int
) -> Completion[T]:
    """The reply as a Completion; an invalid one raises with its usage attached."""
    try:
        value = parse_output(output, schema)
    except LLMOutputError as exc:
        exc.model, exc.tokens_in, exc.tokens_out = model, tokens_in, tokens_out
        raise
    return Completion(value, model, tokens_in, tokens_out)


def check_embeddings(vectors: list[list[float]], count: int) -> list[list[float]]:
    """Fail loudly when a model gives the wrong number or size of vectors."""
    if len(vectors) != count:
        raise LLMError(f"Expected {count} embeddings, got {len(vectors)}")
    for vector in vectors:
        if len(vector) != EMBEDDING_DIM:
            raise LLMError(
                f"Expected {EMBEDDING_DIM} dimensions, got {len(vector)}; "
                "the embedding model doesn't match the database"
            )
    return vectors


# Overloaded, rate limited or down for a moment: worth asking again.
TRANSIENT_STATUSES = frozenset({429, 500, 502, 503, 504})
RETRY_DELAYS = (2.0, 5.0)


async def post_json(
    http: httpx.AsyncClient, provider: str, url: str, body: dict[str, Any]
) -> Any:
    """POST JSON and return the JSON reply, with any failure as an LLMError.

    A provider that is briefly overloaded or rate limited gets a few more tries.
    """
    for delay in (*RETRY_DELAYS, None):
        try:
            response = await http.post(url, json=body)
        except httpx.HTTPError as exc:
            raise LLMError(f"{provider} didn't respond: {exc!r}") from exc
        if response.status_code not in TRANSIENT_STATUSES or delay is None:
            break
        await asyncio.sleep(delay)
    if response.is_error:
        raise LLMError(
            f"{provider} returned HTTP {response.status_code}: {response.text[:500]}"
        )
    try:
        return response.json()
    except ValueError as exc:
        raise LLMError(f"{provider} replied with something other than JSON") from exc
