import asyncio
import uuid
from typing import Any

import httpx2 as httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import insert, select, text
from sqlalchemy.exc import DBAPIError

from app.config import Settings
from app.main import create_app
from app.models import Application, StatusEvent
from tests.conftest import MakeToken, bearer, open_engine

URL = "/api/v1/applications"

Event = tuple[str | None, str]


async def _fetch_events(database_url: str, application_id: str) -> list[Event]:
    async with open_engine(database_url) as engine, engine.connect() as conn:
        rows = await conn.execute(
            select(StatusEvent.from_status, StatusEvent.to_status)
            .where(StatusEvent.application_id == uuid.UUID(application_id))
            .order_by(StatusEvent.changed_at)
        )
        return [(f.value if f else None, t.value) for f, t in rows]


def _events(database_url: str, application_id: str) -> list[Event]:
    return asyncio.run(_fetch_events(database_url, application_id))


def _create(api: TestClient, auth: dict[str, str], **fields: Any) -> str:
    body = {"company": "Acme", "role": "Engineer", **fields}
    response = api.post(URL, json=body, headers=auth)
    assert response.status_code == 201
    application_id: str = response.json()["id"]
    return application_id


def _patch(
    api: TestClient, auth: dict[str, str], application_id: str, **fields: Any
) -> None:
    response = api.patch(f"{URL}/{application_id}", json=fields, headers=auth)
    assert response.status_code == 200


async def _fetch_status(database_url: str, application_id: str) -> str:
    async with open_engine(database_url) as engine, engine.connect() as conn:
        status = await conn.scalar(
            select(Application.status).where(
                Application.id == uuid.UUID(application_id)
            )
        )
        assert status is not None
        return status.value


def test_create_logs_the_first_status(
    api: TestClient, auth: dict[str, str], database_url: str
) -> None:
    saved = _create(api, auth)
    applied = _create(api, auth, status="applied")

    assert _events(database_url, saved) == [(None, "saved")]
    assert _events(database_url, applied) == [(None, "applied")]


def test_each_status_change_is_logged_in_order(
    api: TestClient, auth: dict[str, str], database_url: str
) -> None:
    application_id = _create(api, auth)

    _patch(api, auth, application_id, status="applied")
    _patch(api, auth, application_id, status="interview", notes="Round 1 booked")

    assert _events(database_url, application_id) == [
        (None, "saved"),
        ("saved", "applied"),
        ("applied", "interview"),
    ]


def test_unchanged_status_is_not_logged(
    api: TestClient, auth: dict[str, str], database_url: str
) -> None:
    application_id = _create(api, auth)

    _patch(api, auth, application_id, status="saved")
    _patch(api, auth, application_id, notes="Recruiter replied")

    assert _events(database_url, application_id) == [(None, "saved")]


def test_rejected_update_logs_nothing(
    api: TestClient, auth: dict[str, str], database_url: str
) -> None:
    application_id = _create(api, auth)

    response = api.patch(
        f"{URL}/{application_id}",
        json={"status": "offer", "company": ""},
        headers=auth,
    )

    assert response.status_code == 422
    assert _events(database_url, application_id) == [(None, "saved")]


def test_deleting_an_application_deletes_its_events(
    api: TestClient, auth: dict[str, str], database_url: str
) -> None:
    application_id = _create(api, auth)
    _patch(api, auth, application_id, status="applied")

    api.delete(f"{URL}/{application_id}", headers=auth)

    assert _events(database_url, application_id) == []


def test_another_users_patch_logs_nothing(
    api: TestClient,
    auth: dict[str, str],
    make_token: MakeToken,
    database_url: str,
) -> None:
    application_id = _create(api, auth)
    other = bearer(make_token("github:2"))

    response = api.patch(
        f"{URL}/{application_id}", json={"status": "offer"}, headers=other
    )

    assert response.status_code == 404
    assert _events(database_url, application_id) == [(None, "saved")]


def test_concurrent_status_changes_form_one_chain(
    db_settings: Settings, make_token: MakeToken, database_url: str
) -> None:
    """Two status changes at once: the second must start from the first's status."""

    async def run() -> list[list[Event]]:
        app = create_app(db_settings)
        auth = bearer(make_token())
        histories = []
        async with (
            app.router.lifespan_context(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://testserver"
            ) as client,
        ):
            # Without the row lock, most rounds interleave; a few rounds catch it.
            for _ in range(5):
                created = await client.post(
                    URL, json={"company": "Acme", "role": "Engineer"}, headers=auth
                )
                application_id = created.json()["id"]
                url = f"{URL}/{application_id}"
                await asyncio.gather(
                    client.patch(url, json={"status": "applied"}, headers=auth),
                    client.patch(url, json={"status": "interview"}, headers=auth),
                )
                histories.append(await _fetch_events(database_url, application_id))
        return histories

    for events in asyncio.run(run()):
        assert len(events) == 3
        assert events[0] == (None, "saved")
        # Each change starts where the previous one ended.
        assert events[2][0] == events[1][1]


def test_a_change_that_waited_is_timed_after_the_one_it_waited_for(
    api: TestClient, auth: dict[str, str], database_url: str
) -> None:
    """The second change's transaction can begin first while it waits for the lock."""
    application_id = uuid.UUID(
        api.post(
            URL, json={"company": "Acme", "role": "Engineer"}, headers=auth
        ).json()["id"]
    )

    def event(to_status: str) -> Any:
        return insert(StatusEvent).values(
            application_id=application_id, to_status=to_status
        )

    async def run() -> None:
        async with (
            open_engine(database_url) as engine,
            engine.connect() as waiting,
            engine.connect() as first,
        ):
            await waiting.execute(select(1))  # begins its transaction
            await asyncio.sleep(0.01)
            await first.execute(event("applied"))
            await first.commit()
            await waiting.execute(event("interview"))
            await waiting.commit()

    asyncio.run(run())

    assert _events(database_url, str(application_id)) == [
        (None, "saved"),
        (None, "applied"),
        (None, "interview"),
    ]


def test_status_route_changes_the_status_and_logs_it(
    api: TestClient, auth: dict[str, str], database_url: str
) -> None:
    application_id = _create(api, auth)

    response = api.post(
        f"{URL}/{application_id}/status", json={"status": "applied"}, headers=auth
    )

    assert response.status_code == 200
    assert response.json()["status"] == "applied"
    assert _events(database_url, application_id) == [
        (None, "saved"),
        ("saved", "applied"),
    ]


def test_status_route_with_the_same_status_logs_nothing(
    api: TestClient, auth: dict[str, str], database_url: str
) -> None:
    application_id = _create(api, auth)

    response = api.post(
        f"{URL}/{application_id}/status", json={"status": "saved"}, headers=auth
    )

    assert response.status_code == 200
    assert _events(database_url, application_id) == [(None, "saved")]


def test_status_route_rejects_an_unknown_status(
    api: TestClient, auth: dict[str, str]
) -> None:
    application_id = _create(api, auth)

    response = api.post(
        f"{URL}/{application_id}/status", json={"status": "hired"}, headers=auth
    )

    assert response.status_code == 422


def test_status_route_is_404_for_another_users_application(
    api: TestClient,
    auth: dict[str, str],
    make_token: MakeToken,
    database_url: str,
) -> None:
    application_id = _create(api, auth)
    other = bearer(make_token("github:2"))

    response = api.post(
        f"{URL}/{application_id}/status", json={"status": "offer"}, headers=other
    )

    assert response.status_code == 404
    assert _events(database_url, application_id) == [(None, "saved")]


def test_a_failed_status_change_writes_nothing(
    api: TestClient, auth: dict[str, str], database_url: str
) -> None:
    """The function's two writes are one transaction: if the application can't
    be updated, the status event it already inserted is rolled back."""
    application_id = _create(api, auth)

    async def change_with_a_failing_update() -> None:
        async with open_engine(database_url) as engine, engine.begin() as conn:
            # Fails the UPDATE, which comes after the INSERT. Gone with the rollback.
            await conn.execute(
                text(
                    "CREATE FUNCTION refuse() RETURNS trigger LANGUAGE plpgsql AS "
                    "$$ BEGIN RAISE EXCEPTION 'refused'; END $$"
                )
            )
            await conn.execute(
                text(
                    "CREATE TRIGGER refuse_update BEFORE UPDATE ON applications "
                    "FOR EACH ROW EXECUTE FUNCTION refuse()"
                )
            )
            await conn.execute(
                text(
                    "SELECT change_application_status("
                    "(SELECT user_id FROM applications WHERE id = :id), :id, 'applied')"
                ),
                {"id": uuid.UUID(application_id)},
            )

    with pytest.raises(DBAPIError, match="refused"):
        asyncio.run(change_with_a_failing_update())

    assert _events(database_url, application_id) == [(None, "saved")]
    assert asyncio.run(_fetch_status(database_url, application_id)) == "saved"
