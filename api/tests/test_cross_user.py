"""Users must never see or change each other's data.

Each resource added later (applications, resumes, analyses) adds its own test that
another user's id returns 404.
"""

from fastapi.testclient import TestClient

from tests.conftest import MakeToken, bearer
from tests.pdf import make_pdf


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


def test_applications_are_private(api: TestClient, make_token: MakeToken) -> None:
    ada = bearer(make_token("github:1"))
    bob = bearer(make_token("github:2"))
    created = api.post(
        "/api/v1/applications", json={"company": "Acme", "role": "Dev"}, headers=ada
    ).json()
    url = f"/api/v1/applications/{created['id']}"

    assert api.get("/api/v1/applications", headers=bob).json()["total"] == 0
    assert api.patch(url, json={"notes": "mine now"}, headers=bob).status_code == 404
    assert api.delete(url, headers=bob).status_code == 404

    # Ada's application is untouched.
    page = api.get("/api/v1/applications", headers=ada).json()
    assert page["items"] == [created]


def test_resumes_are_private(api: TestClient, make_token: MakeToken) -> None:
    ada = bearer(make_token("github:1"))
    bob = bearer(make_token("github:2"))
    files = {"file": ("ada.pdf", make_pdf("Ada's resume"), "application/pdf")}
    assert api.post("/api/v1/resumes", files=files, headers=ada).status_code == 201

    assert api.get("/api/v1/resumes/active", headers=bob).status_code == 404
    # Bob's upload doesn't replace Ada's active resume.
    files = {"file": ("bob.pdf", make_pdf("Bob's resume"), "application/pdf")}
    api.post("/api/v1/resumes", files=files, headers=bob)
    active = api.get("/api/v1/resumes/active", headers=ada).json()
    assert active["filename"] == "ada.pdf"
