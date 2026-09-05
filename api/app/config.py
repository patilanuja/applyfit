from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    environment: Literal["local", "test", "prod"] = "local"
    database_url: str = "postgresql+asyncpg://applyfit:applyfit@localhost:5432/applyfit"
    redis_url: str = "redis://localhost:6379/0"
    # Comma-separated list of allowed origins
    cors_origins: str = "http://localhost:3000"


@lru_cache
def get_settings() -> Settings:
    return Settings()
