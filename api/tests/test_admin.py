from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.config import Settings
from app.main import create_app
from tests.conftest import bearer
from tests.fake_llm import FakeLLM

ADMIN_TOKEN = "admin-token-for-tests"
RESET = "/api/v1/admin/reset-guest"


@pytest.fixture
def admin_api(db_settings: Settings) -> Iterator[TestClient]:
    settings = db_settings.model_copy(update={"admin_token": SecretStr(ADMIN_TOKEN)})
    with TestClient(create_app(settings)) as c:
        yield c


def _guest_companies(api: TestClient) -> set[str]:
    token = api.post("/api/v1/auth/guest").json()["token"]
    response = api.get("/api/v1/applications", headers=bearer(token))
    return {a["company"] for a in response.json()["items"]}


def test_reset_seeds_the_guest_account(admin_api: TestClient) -> None:
    response = admin_api.post(RESET, headers=bearer(ADMIN_TOKEN))

    assert response.status_code == 204
    assert "Fernhill Software" in _guest_companies(admin_api)


@pytest.mark.parametrize("headers", [{}, bearer("wrong-token")])
def test_reset_needs_the_admin_token(
    admin_api: TestClient, headers: dict[str, str]
) -> None:
    response = admin_api.post(RESET, headers=headers)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"
    assert _guest_companies(admin_api) == set()


def test_reset_is_off_without_an_admin_token(api: TestClient) -> None:
    response = api.post(RESET, headers=bearer(""))

    assert response.status_code == 404


def test_reset_reports_a_model_outage(admin_api: TestClient, llm: FakeLLM) -> None:
    llm.down = True

    response = admin_api.post(RESET, headers=bearer(ADMIN_TOKEN))

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "service_unavailable"


def test_admin_routes_are_not_in_the_openapi_spec(admin_api: TestClient) -> None:
    paths = admin_api.get("/openapi.json").json()["paths"]
    assert not any(path.startswith("/api/v1/admin") for path in paths)
