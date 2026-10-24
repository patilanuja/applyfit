from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    environment: Literal["local", "test", "prod"] = "local"
    database_url: str = "postgresql+asyncpg://applyfit:applyfit@localhost:5432/applyfit"
    redis_url: str = "redis://localhost:6379/0"
    # Run the job worker in this process. Tests turn it off unless they need it,
    # so an app they build never takes jobs from a local Redis.
    run_worker: bool = True
    # Comma-separated list of allowed origins
    cors_origins: str = "http://localhost:3000"
    # Shared with the web app, which signs API tokens with it (HS256).
    auth_secret: SecretStr = SecretStr("")
    # Bearer token for /api/v1/admin routes, used by the nightly guest reset.
    # Empty turns those routes off.
    admin_token: SecretStr = SecretStr("")

    # LLM backend: ollama locally; model names change often, so they're settings.
    llm_provider: Literal["ollama", "gemini", "groq"] = "ollama"
    ollama_base_url: str = "http://localhost:11434"
    ollama_chat_model: str = "llama3.2:3b"
    ollama_embed_model: str = "nomic-embed-text"
    gemini_api_key: SecretStr = SecretStr("")
    gemini_chat_model: str = "gemini-3.5-flash-lite"
    gemini_embed_model: str = "gemini-embedding-2"
    # Groq makes no embeddings, so LLM_PROVIDER=groq embeds with Gemini.
    groq_api_key: SecretStr = SecretStr("")
    groq_chat_model: str = "openai/gpt-oss-120b"

    # OpenTelemetry: an OTLP/HTTP endpoint such as http://otel-lgtm:4318. Empty
    # exports nothing. Grafana Cloud's auth goes in OTEL_EXPORTER_OTLP_HEADERS.
    otel_exporter_otlp_endpoint: str = ""
    # Share of traces kept: all locally, fewer in prod to stay under free caps.
    otel_traces_sample_rate: float = Field(default=1.0, ge=0, le=1)

    @model_validator(mode="after")
    def require_auth_secret_in_prod(self) -> "Settings":
        if self.environment == "prod" and len(self.auth_secret.get_secret_value()) < 32:
            raise ValueError("AUTH_SECRET must be at least 32 characters in prod")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
