from typing import Annotated

from fastapi import Depends, Request
from pydantic import SecretStr

from app.config import Settings
from app.llm.base import Completion, LLMError, LLMOutputError, LLMProvider, Purpose
from app.llm.gemini import GeminiProvider
from app.llm.groq import GroqProvider
from app.llm.ollama import OllamaProvider

__all__ = [
    "Completion",
    "LLMError",
    "LLMOutputError",
    "LLMProvider",
    "Purpose",
    "LLM",
    "create_provider",
    "get_llm",
]


def create_provider(settings: Settings) -> LLMProvider:
    """The provider LLM_PROVIDER names, configured from the settings."""
    match settings.llm_provider:
        case "ollama":
            return OllamaProvider(
                settings.ollama_base_url,
                settings.ollama_chat_model,
                settings.ollama_embed_model,
            )
        case "gemini":
            return _gemini(settings)
        case "groq":
            return GroqProvider(
                _key(settings.groq_api_key, "GROQ_API_KEY", "groq"),
                settings.groq_chat_model,
                embedder=_gemini(settings),
            )


def get_llm(request: Request) -> LLMProvider:
    """FastAPI dependency: the provider the app opened at startup."""
    provider: LLMProvider = request.app.state.llm
    return provider


LLM = Annotated[LLMProvider, Depends(get_llm)]


def _gemini(settings: Settings) -> GeminiProvider:
    return GeminiProvider(
        _key(settings.gemini_api_key, "GEMINI_API_KEY", settings.llm_provider),
        settings.gemini_chat_model,
        settings.gemini_embed_model,
    )


def _key(secret: SecretStr, name: str, provider: str) -> str:
    if not secret.get_secret_value():
        raise ValueError(f"{name} must be set to use LLM_PROVIDER={provider}")
    return secret.get_secret_value()
