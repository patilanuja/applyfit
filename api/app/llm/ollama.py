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

# nomic-embed-text is trained with these task prefixes and expects them.
PREFIXES: dict[Purpose, str] = {
    "document": "search_document: ",
    "query": "search_query: ",
}


class OllamaProvider(LLMProvider):
    """Models served by a local Ollama, for development."""

    name = "ollama"

    def __init__(
        self,
        base_url: str,
        chat_model: str,
        embed_model: str,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.chat_model = chat_model
        self.embed_model = embed_model
        # A small model on a laptop CPU can take minutes to score a long resume.
        self._http = httpx.AsyncClient(
            base_url=base_url, timeout=300, transport=transport
        )

    async def complete_json[T: BaseModel](
        self, prompt: str, schema: type[T]
    ) -> Completion[T]:
        reply = await post_json(
            self._http,
            "Ollama",
            "/api/chat",
            {
                "model": self.chat_model,
                "messages": [{"role": "user", "content": prompt}],
                # Constrains decoding to the schema; it's still parsed after.
                "format": json_schema(schema),
                "stream": False,
                "options": {"temperature": 0},
            },
        )
        try:
            output = reply["message"]["content"]
        except (KeyError, TypeError) as exc:
            raise LLMError(f"Ollama sent no message: {str(reply)[:500]}") from exc
        return parse_completion(
            output,
            schema,
            model=self.chat_model,
            tokens_in=reply.get("prompt_eval_count", 0),
            tokens_out=reply.get("eval_count", 0),
        )

    async def embed(
        self, texts: list[str], purpose: Purpose = "document"
    ) -> list[list[float]]:
        if not texts:
            return []
        reply = await post_json(
            self._http,
            "Ollama",
            "/api/embed",
            {
                "model": self.embed_model,
                "input": [PREFIXES[purpose] + text for text in texts],
            },
        )
        try:
            vectors: list[list[float]] = reply["embeddings"]
        except (KeyError, TypeError) as exc:
            raise LLMError(f"Ollama sent no embeddings: {str(reply)[:500]}") from exc
        return check_embeddings(vectors, len(texts))

    async def aclose(self) -> None:
        await self._http.aclose()
