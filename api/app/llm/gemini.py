from itertools import batched
from typing import Any

import httpx2 as httpx
from pydantic import BaseModel

from app.llm.base import (
    Completion,
    LLMError,
    LLMProvider,
    Purpose,
    check_embeddings,
    json_schema,
    parse_completion,
    post_json,
)
from app.models.resume import EMBEDDING_DIM

BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
# The most texts one batchEmbedContents call takes.
BATCH_SIZE = 100


def _embedding_text(text: str, purpose: Purpose) -> str:
    # gemini-embedding-2 takes no task type; the task goes in the text instead.
    if purpose == "query":
        return f"task: search result | query: {text}"
    return f"title: none | text: {text}"


class GeminiProvider(LLMProvider):
    """Google's Gemini API, the hosted default."""

    name = "gemini"

    def __init__(
        self,
        api_key: str,
        chat_model: str,
        embed_model: str,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.chat_model = chat_model
        self.embed_model = embed_model
        self._http = httpx.AsyncClient(
            base_url=BASE_URL,
            headers={"x-goog-api-key": api_key},
            timeout=60,
            transport=transport,
        )

    async def complete_json[T: BaseModel](
        self, prompt: str, schema: type[T]
    ) -> Completion[T]:
        reply = await post_json(
            self._http,
            "Gemini",
            f"/models/{self.chat_model}:generateContent",
            {
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {
                    "responseMimeType": "application/json",
                    "responseJsonSchema": json_schema(schema),
                    "temperature": 0,
                },
            },
        )
        try:
            parts: list[dict[str, Any]] = reply["candidates"][0]["content"]["parts"]
        except (KeyError, IndexError, TypeError) as exc:
            # A blocked prompt or a cut-off answer comes back without parts.
            raise LLMError(f"Gemini sent no text: {str(reply)[:500]}") from exc
        output = "".join(p.get("text", "") for p in parts if not p.get("thought"))
        usage = reply.get("usageMetadata", {})
        return parse_completion(
            output,
            schema,
            model=self.chat_model,
            tokens_in=usage.get("promptTokenCount", 0),
            # Thinking is billed as output, so it counts here too.
            tokens_out=usage.get("candidatesTokenCount", 0)
            + usage.get("thoughtsTokenCount", 0),
        )

    async def embed(
        self, texts: list[str], purpose: Purpose = "document"
    ) -> list[list[float]]:
        vectors: list[list[float]] = []
        for batch in batched(texts, BATCH_SIZE):
            reply = await post_json(
                self._http,
                "Gemini",
                f"/models/{self.embed_model}:batchEmbedContents",
                {
                    "requests": [
                        {
                            "model": f"models/{self.embed_model}",
                            "content": {
                                "parts": [{"text": _embedding_text(t, purpose)}]
                            },
                            # Renormalized by the model at this size.
                            "outputDimensionality": EMBEDDING_DIM,
                        }
                        for t in batch
                    ]
                },
            )
            try:
                vectors += [e["values"] for e in reply["embeddings"]]
            except (KeyError, TypeError) as exc:
                raise LLMError(
                    f"Gemini sent no embeddings: {str(reply)[:500]}"
                ) from exc
        return check_embeddings(vectors, len(texts))

    async def aclose(self) -> None:
        await self._http.aclose()
