"""Users must never see or change each other's data.

Each resource added later (applications, resumes, analyses) adds its own test that
another user's id returns 404.
"""

from fastapi.testclient import TestClient

from tests.conftest import MakeToken, bearer


def _me(api: TestClient, token: str) -> dict[str, object]:
    response = api.get("/api/v1/me", headers=bearer(token))
    assert response.status_code == 200
    body: dict[str, object] = response.json()
    return body


def test_each_user_sees_only_their_own_profile(
    api: TestClient, make_token: MakeToken
) -> None:
    ada = _me(api, make_token("github:1", name="Ada", email="ada@example.com"))
    bob = _me(api, make_token("github:2", name="Bob", email="bob@example.com"))

    assert ada["id"] != bob["id"]
    assert _me(api, make_token("github:1"))["id"] == ada["id"]
    assert _me(api, make_token("github:2"))["id"] == bob["id"]


def test_matching_email_does_not_link_accounts(
    api: TestClient, make_token: MakeToken
) -> None:
    bob = _me(api, make_token("github:2", name="Bob", email="bob@example.com"))

    # Identity comes from the GitHub id alone, never from profile claims.
    mallory = _me(api, make_token("github:3", name="Bob", email="bob@example.com"))

    assert mallory["id"] != bob["id"]
    assert _me(api, make_token("github:2", name="Bob", email="bob@example.com")) == bob


def test_profile_update_changes_only_that_user(
    api: TestClient, make_token: MakeToken
) -> None:
    _me(api, make_token("github:1", name="Ada"))
    bob = _me(api, make_token("github:2", name="Bob"))

    _me(api, make_token("github:1", name="Ada L."))

    assert _me(api, make_token("github:2", name="Bob")) == bob
