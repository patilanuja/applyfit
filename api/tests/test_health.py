import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from tests.conftest import UNREACHABLE_REDIS

# Nothing listens on port 1, so connections are refused straight away.
UNREACHABLE_DB = "postgresql+asyncpg://applyfit:applyfit@127.0.0.1:1/applyfit"


@pytest.fixture
def live_settings(db_settings: Settings, redis_url: str) -> Settings:
    return db_settings.model_copy(update={"redis_url": redis_url})


def _get_health(settings: Settings) -> tuple[int, dict[str, str]]:
    with TestClient(create_app(settings)) as client:
        response = client.get("/health")
    return response.status_code, response.json()


def test_health_ok_when_db_and_redis_are_up(live_settings: Settings) -> None:
    assert _get_health(live_settings) == (
        200,
        {"status": "ok", "db": "ok", "redis": "ok"},
    )


def test_health_degraded_when_redis_is_down(live_settings: Settings) -> None:
    settings = live_settings.model_copy(update={"redis_url": UNREACHABLE_REDIS})
    assert _get_health(settings) == (
        503,
        {"status": "degraded", "db": "ok", "redis": "down"},
    )


def test_health_degraded_when_db_is_down(live_settings: Settings) -> None:
    settings = live_settings.model_copy(update={"database_url": UNREACHABLE_DB})
    assert _get_health(settings) == (
        503,
        {"status": "degraded", "db": "down", "redis": "ok"},
    )
