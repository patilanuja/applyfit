import jwt
import pytest
from fastapi.testclient import TestClient

from tests.conftest import MakeToken, bearer


def test_missing_token_is_rejected(api: TestClient) -> None:
    response = api.get("/api/v1/me")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_other_auth_schemes_are_rejected(api: TestClient) -> None:
    response = api.get("/api/v1/me", headers={"Authorization": "Basic dXNlcjpwYXNz"})
    assert response.status_code == 401


@pytest.mark.parametrize(
    "overrides",
    [
        pytest.param({"secret": "another-secret-at-least-32-bytes-long"}, id="secret"),
        pytest.param({"ttl": -10}, id="expired"),
        pytest.param({"aud": "someone-else"}, id="audience"),
        pytest.param({"iss": "someone-else"}, id="issuer"),
        pytest.param({"exp": None}, id="no-expiry"),
        pytest.param({"iat": None}, id="no-issued-at"),
        pytest.param({"sub": "user:1"}, id="unknown-subject"),
        pytest.param({"sub": "github:abc"}, id="non-numeric-github-id"),
    ],
)
def test_invalid_tokens_are_rejected(
    api: TestClient, make_token: MakeToken, overrides: dict[str, object]
) -> None:
    response = api.get("/api/v1/me", headers=bearer(make_token(**overrides)))
    assert response.status_code == 401


def test_garbage_token_is_rejected(api: TestClient) -> None:
    assert api.get("/api/v1/me", headers=bearer("not-a-jwt")).status_code == 401


def test_unsigned_token_is_rejected(api: TestClient) -> None:
    token = jwt.encode(
        {"sub": "github:1", "aud": "applyfit-api", "iss": "applyfit-web"},
        key=None,
        algorithm="none",
    )
    assert api.get("/api/v1/me", headers=bearer(token)).status_code == 401


def test_valid_token_creates_the_user(api: TestClient, make_token: MakeToken) -> None:
    token = make_token(
        "github:42",
        name="Ada Lovelace",
        email="ada@example.com",
        picture="https://avatars.githubusercontent.com/u/42?v=4",
    )
    response = api.get("/api/v1/me", headers=bearer(token))

    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Ada Lovelace"
    assert body["email"] == "ada@example.com"
    assert body["avatar_url"] == "https://avatars.githubusercontent.com/u/42?v=4"
    assert body["is_guest"] is False


def test_same_github_id_is_the_same_user(
    api: TestClient, make_token: MakeToken
) -> None:
    first = api.get("/api/v1/me", headers=bearer(make_token("github:42", name="Ada")))
    second = api.get(
        "/api/v1/me", headers=bearer(make_token("github:42", name="Ada L."))
    )

    assert first.json()["id"] == second.json()["id"]
    # The profile follows the latest GitHub data.
    assert second.json()["name"] == "Ada L."
