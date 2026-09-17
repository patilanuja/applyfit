import asyncio
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from testcontainers.community.postgres import PostgresContainer
from testcontainers.community.redis import RedisContainer

from app.config import Settings
from app.main import create_app
from app.models import Base

API_DIR = Path(__file__).resolve().parent.parent


@pytest.fixture
def settings() -> Settings:
    return Settings(environment="test", cors_origins="http://testserver")


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as c:
        yield c


@pytest.fixture(scope="session")
def database_url() -> Iterator[str]:
    """A throwaway Postgres with pgvector, migrated to head, shared by the session."""
    with PostgresContainer("pgvector/pgvector:pg16", driver="asyncpg") as postgres:
        url = postgres.get_connection_url()
        config = Config(API_DIR / "alembic.ini")
        config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
        command.upgrade(config, "head")
        yield url


@pytest.fixture(scope="session")
def redis_url() -> Iterator[str]:
    with RedisContainer("redis:7-alpine") as redis:
        host = redis.get_container_host_ip()
        port = redis.get_exposed_port(6379)
        yield f"redis://{host}:{port}/0"


async def _truncate_all(database_url: str) -> None:
    engine = create_async_engine(database_url)
    tables = ", ".join(t.name for t in Base.metadata.sorted_tables)
    async with engine.begin() as conn:
        await conn.execute(text(f"TRUNCATE {tables} CASCADE"))
    await engine.dispose()


@pytest.fixture
def db_settings(settings: Settings, database_url: str) -> Iterator[Settings]:
    """Settings that point at the test database; every table is emptied afterwards."""
    yield settings.model_copy(update={"database_url": database_url})
    asyncio.run(_truncate_all(database_url))
