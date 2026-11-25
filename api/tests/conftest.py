import asyncio
import time
import uuid
from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import asynccontextmanager
from pathlib import Path

import jwt
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from opentelemetry import metrics, trace
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import (
    HistogramDataPoint,
    InMemoryMetricReader,
    NumberDataPoint,
)
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from redis import Redis
from sqlalchemy import insert, text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine
from testcontainers.community.postgres import PostgresContainer
from testcontainers.community.redis import RedisContainer

from app.config import Settings
from app.db import create_engine
from app.main import create_app
from app.models import Base, Resume, ResumeChunk, User
from tests.fake_llm import FakeLLM, embedding

API_DIR = Path(__file__).resolve().parent.parent


TEST_AUTH_SECRET = "test-secret-that-is-at-least-32-bytes-long"


@pytest.fixture(scope="session")
def _telemetry() -> tuple[InMemorySpanExporter, InMemoryMetricReader]:
    """Global providers that keep telemetry in memory; set once, as OTel allows."""
    exporter = InMemorySpanExporter()
    tracer_provider = TracerProvider()
    tracer_provider.add_span_processor(SimpleSpanProcessor(exporter))
    trace.set_tracer_provider(tracer_provider)
    reader = InMemoryMetricReader()
    metrics.set_meter_provider(MeterProvider(metric_readers=[reader]))
    return exporter, reader


@pytest.fixture
def spans(
    _telemetry: tuple[InMemorySpanExporter, InMemoryMetricReader],
) -> InMemorySpanExporter:
    """The spans finished during the test."""
    exporter, _ = _telemetry
    exporter.clear()
    return exporter


@pytest.fixture
def metric_reader(
    _telemetry: tuple[InMemorySpanExporter, InMemoryMetricReader],
) -> InMemoryMetricReader:
    _, reader = _telemetry
    return reader


def histogram_bounds(reader: InMemoryMetricReader, name: str) -> list[float]:
    """The bucket bounds of the named histogram, once it has a point."""
    data = reader.get_metrics_data()
    assert data is not None
    for resource in data.resource_metrics:
        for scope in resource.scope_metrics:
            for metric in scope.metrics:
                point = metric.data.data_points[0]
                if metric.name == name and isinstance(point, HistogramDataPoint):
                    return list(point.explicit_bounds)
    raise AssertionError(f"no {name} histogram")


Points = dict[tuple[str, frozenset[tuple[str, object]]], float]


@pytest.fixture
def read_metrics(
    _telemetry: tuple[InMemorySpanExporter, InMemoryMetricReader],
) -> Callable[[], Points]:
    """Every metric point so far: sums and counters by value, histograms by count."""
    _, reader = _telemetry

    def read() -> Points:
        points: Points = {}
        data = reader.get_metrics_data()
        for resource in data.resource_metrics if data else []:
            for scope in resource.scope_metrics:
                for metric in scope.metrics:
                    for point in metric.data.data_points:
                        attributes = frozenset((point.attributes or {}).items())
                        points[(metric.name, attributes)] = (
                            point.value
                            if isinstance(point, NumberDataPoint)
                            else point.count
                        )
        return points

    return read


@pytest.fixture
def llm() -> FakeLLM:
    return FakeLLM()


@pytest.fixture(autouse=True)
def _no_real_llm(monkeypatch: pytest.MonkeyPatch, llm: FakeLLM) -> None:
    """Every app a test builds gets the fake provider, never a real model."""
    monkeypatch.setattr("app.main.create_provider", lambda settings: llm)


@pytest.fixture
def settings() -> Settings:
    return Settings(
        environment="test",
        auth_secret=TEST_AUTH_SECRET,
        run_worker=False,
    )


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


# Nothing listens on port 1, so connections are refused straight away.
UNREACHABLE_REDIS = "redis://127.0.0.1:1/0"


@pytest.fixture(scope="session")
def _redis_server() -> Iterator[str]:
    with RedisContainer("redis:7-alpine") as redis:
        host = redis.get_container_host_ip()
        port = redis.get_exposed_port(6379)
        yield f"redis://{host}:{port}/0"


@pytest.fixture
def redis_url(_redis_server: str) -> str:
    """The test Redis, emptied first."""
    with Redis.from_url(_redis_server) as redis:
        redis.flushdb()
    return _redis_server


@asynccontextmanager
async def open_engine(database_url: str) -> AsyncIterator[AsyncEngine]:
    """An engine made like the app's, disposed of afterwards."""
    engine = create_engine(database_url)
    try:
        yield engine
    finally:
        await engine.dispose()


async def _truncate_all(database_url: str) -> None:
    tables = ", ".join(t.name for t in Base.metadata.sorted_tables)
    async with open_engine(database_url) as engine, engine.begin() as conn:
        await conn.execute(text(f"TRUNCATE {tables} CASCADE"))


@pytest.fixture
def db_settings(settings: Settings, database_url: str) -> Iterator[Settings]:
    """Settings that point at the test database; every table is emptied afterwards."""
    yield settings.model_copy(update={"database_url": database_url})
    asyncio.run(_truncate_all(database_url))


@pytest.fixture
def api(db_settings: Settings) -> Iterator[TestClient]:
    """A client for the app backed by the test database."""
    with TestClient(create_app(db_settings)) as c:
        yield c


MakeToken = Callable[..., str]


@pytest.fixture
def make_token() -> MakeToken:
    """Sign a token like the web app does. Pass a claim as None to leave it out."""

    def _make(
        sub: str = "github:1",
        *,
        secret: str = TEST_AUTH_SECRET,
        ttl: int = 900,
        **claims: object,
    ) -> str:
        now = int(time.time())
        payload = {
            "sub": sub,
            "iss": "applyfit-web",
            "aud": "applyfit-api",
            "iat": now,
            "exp": now + ttl,
            **claims,
        }
        payload = {k: v for k, v in payload.items() if v is not None}
        return jwt.encode(payload, secret, algorithm="HS256")

    return _make


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def auth(make_token: MakeToken) -> dict[str, str]:
    return bearer(make_token("github:1"))


def guest_auth(api: TestClient) -> dict[str, str]:
    """Sign in as the guest."""
    response = api.post("/api/v1/auth/guest")
    assert response.status_code == 200
    return bearer(response.json()["token"])


async def seed_resume(
    conn: AsyncConnection, chunks: list[str], user_id: uuid.UUID | None = None
) -> uuid.UUID:
    """A resume made of these chunks, embedded like the fake LLM does.

    It belongs to the given user, or to a new one.
    """
    if user_id is None:
        user_id = uuid.uuid4()
        await conn.execute(insert(User).values(id=user_id))
    resume_id = uuid.uuid4()
    await conn.execute(
        insert(Resume).values(
            id=resume_id, user_id=user_id, filename="cv.pdf", raw_text=""
        )
    )
    await conn.execute(
        insert(ResumeChunk),
        [
            {
                "resume_id": resume_id,
                "chunk_index": index,
                "content": content,
                "embedding": embedding(content),
            }
            for index, content in enumerate(chunks)
        ],
    )
    return resume_id
