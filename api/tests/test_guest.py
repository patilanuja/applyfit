from fastapi.testclient import TestClient

from tests.conftest import MakeToken, bearer


def _guest_token(api: TestClient) -> str:
    response = api.post("/api/v1/auth/guest")
    assert response.status_code == 200
    token: str = response.json()["token"]
    return token


def test_guest_login_returns_a_working_token(api: TestClient) -> None:
    response = api.get("/api/v1/me", headers=bearer(_guest_token(api)))

    assert response.status_code == 200
    assert response.json()["is_guest"] is True
    assert response.json()["name"] == "Guest"


def test_every_guest_login_shares_one_account(api: TestClient) -> None:
    first = api.get("/api/v1/me", headers=bearer(_guest_token(api))).json()
    second = api.get("/api/v1/me", headers=bearer(_guest_token(api))).json()
    assert first["id"] == second["id"]


def test_guest_is_separate_from_github_users(
    api: TestClient, make_token: MakeToken
) -> None:
    guest = api.get("/api/v1/me", headers=bearer(_guest_token(api))).json()
    user = api.get("/api/v1/me", headers=bearer(make_token("github:1"))).json()
    assert guest["id"] != user["id"]
    assert user["is_guest"] is False
