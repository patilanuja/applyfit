"""Every error response has the shape {"error": {"code": ..., "message": ...}}."""

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from tests.conftest import MakeToken, bearer

URL = "/api/v1/applications"


def test_unknown_route(client: TestClient) -> None:
    response = client.get("/api/v1/nope")

    assert response.status_code == 404
    assert response.json() == {"error": {"code": "not_found", "message": "Not Found"}}


def test_method_not_allowed(client: TestClient) -> None:
    response = client.delete("/api/v1/me")

    assert response.status_code == 405
    assert response.json()["error"]["code"] == "method_not_allowed"


def test_unauthorized_keeps_the_challenge_header(client: TestClient) -> None:
    response = client.get("/api/v1/me")

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"
    assert response.json() == {
        "error": {"code": "unauthorized", "message": "Not authenticated"}
    }


def test_missing_application(api: TestClient, make_token: MakeToken) -> None:
    response = api.delete(
        f"{URL}/00000000-0000-0000-0000-000000000000",
        headers=bearer(make_token()),
    )

    assert response.status_code == 404
    assert response.json() == {
        "error": {"code": "not_found", "message": "Application not found"}
    }


def test_validation_error_lists_each_field(
    api: TestClient, make_token: MakeToken
) -> None:
    response = api.post(
        URL, json={"company": "", "status": "ghosted"}, headers=bearer(make_token())
    )

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert error["message"] == "The request is not valid"
    assert sorted(d["field"] for d in error["details"]) == [
        "company",
        "role",
        "status",
    ]
    assert all(d["message"] for d in error["details"])


def test_query_validation_error(api: TestClient, make_token: MakeToken) -> None:
    response = api.get(URL, params={"limit": 0}, headers=bearer(make_token()))

    assert response.status_code == 422
    assert [d["field"] for d in response.json()["error"]["details"]] == ["limit"]


def test_malformed_json(api: TestClient, make_token: MakeToken) -> None:
    response = api.post(
        URL,
        content=b"{not json",
        headers={**bearer(make_token()), "Content-Type": "application/json"},
    )

    assert response.status_code == 422
    assert response.json()["error"]["details"] == [
        {"field": "body", "message": "JSON decode error"}
    ]


def test_null_for_a_required_field_names_the_field(
    api: TestClient, make_token: MakeToken
) -> None:
    auth = bearer(make_token())
    created = api.post(URL, json={"company": "Acme", "role": "Dev"}, headers=auth)

    response = api.patch(
        f"{URL}/{created.json()['id']}",
        json={"company": None, "status": None},
        headers=auth,
    )

    assert response.status_code == 422
    assert response.json()["error"]["details"] == [
        {"field": "company", "message": "cannot be null"},
        {"field": "status", "message": "cannot be null"},
    ]


def test_own_validator_messages_have_no_prefix(
    api: TestClient, make_token: MakeToken
) -> None:
    response = api.post(
        URL,
        json={"company": "Acme", "role": "Dev", "notes": "a\x00b"},
        headers=bearer(make_token()),
    )

    assert response.json()["error"]["details"] == [
        {"field": "notes", "message": "must not contain NUL characters"}
    ]


def test_unexpected_error_hides_internals(settings: Settings) -> None:
    app = create_app(settings)

    @app.get("/boom")
    async def boom() -> None:
        raise RuntimeError("secret connection string")

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/boom")

    assert response.status_code == 500
    assert response.json() == {
        "error": {
            "code": "internal_error",
            "message": "Something went wrong on our side",
        }
    }


def test_openapi_documents_the_error_shape(client: TestClient) -> None:
    spec = client.get("/openapi.json").json()

    responses = spec["paths"]["/api/v1/applications"]["post"]["responses"]
    assert responses["default"]["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/ErrorResponse"
    }
    assert "422" not in responses
    assert "HTTPValidationError" not in spec["components"]["schemas"]
