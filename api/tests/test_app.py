import pytest
from fastapi.testclient import TestClient

from app.config import Settings


def test_openapi_schema_is_served(client: TestClient) -> None:
    response = client.get("/openapi.json")
    assert response.status_code == 200
    assert response.json()["info"]["title"] == "ApplyFit API"


def test_cors_allows_configured_origin(client: TestClient) -> None:
    response = client.options(
        "/openapi.json",
        headers={"Origin": "http://testserver", "Access-Control-Request-Method": "GET"},
    )
    assert response.headers["access-control-allow-origin"] == "http://testserver"


def test_cors_rejects_other_origins(client: TestClient) -> None:
    response = client.options(
        "/openapi.json",
        headers={
            "Origin": "http://evil.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert "access-control-allow-origin" not in response.headers


def test_settings_read_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENVIRONMENT", "prod")
    monkeypatch.setenv("AUTH_SECRET", "x" * 32)
    assert Settings().environment == "prod"


def test_prod_requires_a_long_auth_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENVIRONMENT", "prod")
    monkeypatch.setenv("AUTH_SECRET", "too-short")
    with pytest.raises(ValueError, match="AUTH_SECRET"):
        Settings()
