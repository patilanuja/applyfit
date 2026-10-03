from pydantic import SecretStr

from app.config import Settings
from app.llm.base import Completion, LLMError, LLMOutputError, LLMProvider, Purpose
from app.llm.gemini import GeminiProvider
from app.llm.ollama import OllamaProvider

__all__ = [
    "Completion",
    "LLMError",
    "LLMOutputError",
    "LLMProvider",
    "Purpose",
    "create_provider",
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
            return GeminiProvider(
                _key(settings.gemini_api_key, "GEMINI_API_KEY", "gemini"),
                settings.gemini_chat_model,
                settings.gemini_embed_model,
            )


def _key(secret: SecretStr, name: str, provider: str) -> str:
    if not secret.get_secret_value():
        raise ValueError(f"{name} must be set to use LLM_PROVIDER={provider}")
    return secret.get_secret_value()
