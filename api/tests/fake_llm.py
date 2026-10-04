import math
import re
import zlib

from pydantic import BaseModel

from app.llm import Completion, LLMError, LLMProvider, Purpose
from app.models.resume import EMBEDDING_DIM


def embedding(text: str) -> list[float]:
    """A unit bag-of-words vector: texts sharing words point the same way."""
    vector = [0.0] * EMBEDDING_DIM
    for word in re.findall(r"\w+", text.lower()):
        vector[zlib.crc32(word.encode()) % EMBEDDING_DIM] += 1
    norm = math.sqrt(sum(x * x for x in vector)) or 1.0
    return [x / norm for x in vector]


class FakeLLM(LLMProvider):
    """Embeds without a model; set `down` to make every call fail."""

    name = "fake"

    def __init__(self) -> None:
        self.down = False
        self.embedded: list[tuple[list[str], Purpose]] = []

    async def complete_json[T: BaseModel](
        self, prompt: str, schema: type[T]
    ) -> Completion[T]:
        raise NotImplementedError

    async def embed(
        self, texts: list[str], purpose: Purpose = "document"
    ) -> list[list[float]]:
        if self.down:
            raise LLMError("Fake LLM is down")
        self.embedded.append((texts, purpose))
        return [embedding(text) for text in texts]

    async def aclose(self) -> None:
        pass
