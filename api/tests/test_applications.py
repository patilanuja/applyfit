from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.conftest import MakeToken, bearer

URL = "/api/v1/applications"


@pytest.fixture
def auth(make_token: MakeToken) -> dict[str, str]:
    return bearer(make_token("github:1"))


def _create(api: TestClient, auth: dict[str, str], **fields: Any) -> dict[str, Any]:
    body = {"company": "Acme", "role": "Backend Engineer", **fields}
    response = api.post(URL, json=body, headers=auth)
    assert response.status_code == 201, response.text
    created: dict[str, Any] = response.json()
    return created


def _ids(page: dict[str, Any]) -> list[str]:
    return [a["id"] for a in page["items"]]


def test_create_application_with_defaults(
    api: TestClient, auth: dict[str, str]
) -> None:
    created = _create(api, auth, company="  Acme  ")

    assert created["company"] == "Acme"
    assert created["status"] == "saved"
    assert created["job_url"] is None
    assert created["created_at"] and created["updated_at"]


def test_create_application_with_all_fields(
    api: TestClient, auth: dict[str, str]
) -> None:
    created = _create(
        api,
        auth,
        job_url="https://jobs.example.com/42",
        job_description="Python, FastAPI, Postgres",
        status="applied",
        follow_up_on="2026-10-01",
        notes="Referred by Sam",
    )

    assert created["job_url"] == "https://jobs.example.com/42"
    assert created["status"] == "applied"
    assert created["follow_up_on"] == "2026-10-01"


@pytest.mark.parametrize(
    "body",
    [
        {"role": "Engineer"},
        {"company": "   ", "role": "Engineer"},
        {"company": "Acme", "role": "Engineer", "status": "ghosted"},
        {"company": "Acme", "role": "Engineer", "job_url": "javascript:alert(1)"},
        {"company": "Acme", "role": "Engineer", "job_description": "x" * 12_001},
        {"company": "Acme", "role": "Engineer", "notes": "x" * 10_001},
        {"company": "Acme", "role": "Engineer", "job_url": "https://"},
        {"company": "Ac\x00me", "role": "Engineer"},
        {"company": "Acme", "role": "Engineer", "notes": "a\x00b"},
        {"company": "Acme", "role": "Engineer", "job_description": "a\x00b"},
        {"company": "Acme", "role": "Engineer", "job_url": "https://a.com/\x00"},
    ],
)
def test_create_rejects_invalid_input(
    api: TestClient, auth: dict[str, str], body: dict[str, Any]
) -> None:
    assert api.post(URL, json=body, headers=auth).status_code == 422


def test_job_url_scheme_is_case_insensitive(
    api: TestClient, auth: dict[str, str]
) -> None:
    created = _create(api, auth, job_url="HTTPS://jobs.example.com/42")

    assert created["job_url"] == "HTTPS://jobs.example.com/42"


def test_list_returns_newest_first(api: TestClient, auth: dict[str, str]) -> None:
    first = _create(api, auth, company="First")
    second = _create(api, auth, company="Second")

    response = api.get(URL, headers=auth)

    assert response.status_code == 200
    assert _ids(response.json()) == [second["id"], first["id"]]


def test_update_changes_only_sent_fields(api: TestClient, auth: dict[str, str]) -> None:
    created = _create(api, auth, notes="Keep me")

    response = api.patch(
        f"{URL}/{created['id']}", json={"status": "interview"}, headers=auth
    )

    assert response.status_code == 200
    updated = response.json()
    assert updated["status"] == "interview"
    assert updated["notes"] == "Keep me"
    assert updated["updated_at"] >= created["updated_at"]


def test_update_can_clear_optional_fields(
    api: TestClient, auth: dict[str, str]
) -> None:
    created = _create(api, auth, notes="Old note")

    response = api.patch(f"{URL}/{created['id']}", json={"notes": None}, headers=auth)

    assert response.json()["notes"] is None


def test_update_rejects_nul_characters(api: TestClient, auth: dict[str, str]) -> None:
    created = _create(api, auth)

    response = api.patch(
        f"{URL}/{created['id']}", json={"notes": "a\x00b"}, headers=auth
    )

    assert response.status_code == 422


@pytest.mark.parametrize("field", ["company", "role", "status"])
def test_update_rejects_null_for_required_fields(
    api: TestClient, auth: dict[str, str], field: str
) -> None:
    created = _create(api, auth)

    response = api.patch(f"{URL}/{created['id']}", json={field: None}, headers=auth)

    assert response.status_code == 422


def test_delete_removes_the_application(api: TestClient, auth: dict[str, str]) -> None:
    created = _create(api, auth)

    assert api.delete(f"{URL}/{created['id']}", headers=auth).status_code == 204
    assert api.get(URL, headers=auth).json()["total"] == 0
    assert api.delete(f"{URL}/{created['id']}", headers=auth).status_code == 404


def test_unknown_id_is_404(api: TestClient, auth: dict[str, str]) -> None:
    missing = f"{URL}/00000000-0000-0000-0000-000000000000"

    assert api.patch(missing, json={"notes": "x"}, headers=auth).status_code == 404
    assert api.delete(missing, headers=auth).status_code == 404


def test_requires_auth(api: TestClient) -> None:
    assert api.get(URL).status_code == 401
    assert api.post(URL, json={"company": "Acme", "role": "Dev"}).status_code == 401


def test_filter_by_status(api: TestClient, auth: dict[str, str]) -> None:
    applied = _create(api, auth, status="applied")
    _create(api, auth, status="saved")

    page = api.get(URL, params={"status": "applied"}, headers=auth).json()

    assert _ids(page) == [applied["id"]]
    assert page["total"] == 1


def test_search_matches_company_or_role_ignoring_case(
    api: TestClient, auth: dict[str, str]
) -> None:
    by_company = _create(api, auth, company="Stripe", role="Engineer")
    by_role = _create(api, auth, company="Acme", role="Stripe Integrations Lead")
    _create(api, auth, company="Globex", role="Designer")

    page = api.get(URL, params={"q": "stripe"}, headers=auth).json()

    assert _ids(page) == [by_role["id"], by_company["id"]]


def test_search_treats_wildcards_literally(
    api: TestClient, auth: dict[str, str]
) -> None:
    percent = _create(api, auth, company="100% Remote")
    _create(api, auth, company="Acme")

    assert _ids(api.get(URL, params={"q": "%"}, headers=auth).json()) == [percent["id"]]
    assert api.get(URL, params={"q": "_"}, headers=auth).json()["total"] == 0


def test_blank_search_is_ignored(api: TestClient, auth: dict[str, str]) -> None:
    _create(api, auth, company="Acme")

    assert api.get(URL, params={"q": "   "}, headers=auth).json()["total"] == 1


def test_filters_combine(api: TestClient, auth: dict[str, str]) -> None:
    match = _create(api, auth, company="Stripe", status="interview")
    _create(api, auth, company="Stripe", status="saved")
    _create(api, auth, company="Acme", status="interview")

    page = api.get(
        URL, params={"q": "stripe", "status": "interview"}, headers=auth
    ).json()

    assert _ids(page) == [match["id"]]


def test_pagination(api: TestClient, auth: dict[str, str]) -> None:
    created = [_create(api, auth, company=f"Company {i}") for i in range(5)]
    newest_first = [a["id"] for a in reversed(created)]

    first = api.get(URL, params={"limit": 2}, headers=auth).json()
    last = api.get(URL, params={"limit": 2, "offset": 4}, headers=auth).json()

    assert _ids(first) == newest_first[:2]
    assert (first["total"], first["limit"], first["offset"]) == (5, 2, 0)
    assert _ids(last) == newest_first[4:]
    assert last["total"] == 5


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": 101},
        {"offset": -1},
        {"status": "ghosted"},
        {"q": "Ac\x00"},
    ],
)
def test_list_rejects_invalid_params(
    api: TestClient, auth: dict[str, str], params: dict[str, Any]
) -> None:
    assert api.get(URL, params=params, headers=auth).status_code == 422
