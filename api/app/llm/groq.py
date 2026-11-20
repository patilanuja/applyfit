import httpx2 as httpx
from pydantic import BaseModel

from app.llm.base import (
    Completion,
    LLMError,
    LLMProvider,
    Purpose,
    json_schema,
    parse_completion,
    post_json,
)

BASE_URL = "https://api.groq.com/openai/v1"


class GroqProvider(LLMProvider):
    """Groq for chat; it has no embeddings, so another provider makes those."""

    name = "groq"

    def __init__(
        self,
        api_key: str,
        chat_model: str,
        embedder: LLMProvider,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.chat_model = chat_model
        self.embedder = embedder
        self._http = httpx.AsyncClient(
            base_url=BASE_URL,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=60,
            transport=transport,
        )

    async def complete_json[T: BaseModel](
        self, prompt: str, schema: type[T]
    ) -> Completion[T]:
        reply = await post_json(
            self._http,
            "Groq",
            "/chat/completions",
            {
                "model": self.chat_model,
                "messages": [{"role": "user", "content": prompt}],
                # Not strict: strict mode needs every field required, and the
                # reply is validated against the schema anyway.
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {
                        "name": schema.__name__,
                        "strict": False,
                        "schema": json_schema(schema),
                    },
                },
                "temperature": 0,
            },
        )
        try:
            output = reply["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            output = None
        # Content is null when the model refuses or spends its budget reasoning.
        if not isinstance(output, str):
            raise LLMError(f"Groq sent no message: {str(reply)[:500]}")
        usage = reply.get("usage", {})
        return parse_completion(
            output,
            schema,
            model=self.chat_model,
            tokens_in=usage.get("prompt_tokens", 0),
            tokens_out=usage.get("completion_tokens", 0),
        )

    async def embed(
        self, texts: list[str], purpose: Purpose = "document"
    ) -> list[list[float]]:
        return await self.embedder.embed(texts, purpose)

    async def aclose(self) -> None:
        await self._http.aclose()
        await self.embedder.aclose()
