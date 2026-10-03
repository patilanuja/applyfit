from app.config import Settings
from app.llm.base import Completion, LLMError, LLMOutputError, LLMProvider, Purpose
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
