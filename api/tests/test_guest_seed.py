import asyncio
from datetime import UTC, date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.db import create_engine, create_sessionmaker
from app.llm import LLMError
from app.models import FitAnalysis, ResumeChunk, StatusEvent
from app.services.chunking import chunk_text
from app.services.guest_seed import APPLICATIONS, RESUME, seed_guest
from tests.conftest import MakeToken, bearer
from tests.fake_llm import FakeLLM

NOW = datetime(2026, 10, 23, 15, 0, tzinfo=UTC)


def _seed(database_url: str, llm: FakeLLM, now: datetime = NOW) -> None:
    async def run() -> None:
        engine = create_engine(database_url)
        try:
            await seed_guest(create_sessionmaker(engine), llm, now)
        finally:
            await engine.dispose()

    asyncio.run(run())


def _count(database_url: str, model: type) -> int:
    async def run() -> int:
        engine = create_engine(database_url)
        async with create_sessionmaker(engine)() as session:
            count = await session.scalar(select(func.count()).select_from(model))
        await engine.dispose()
        return count or 0

    return asyncio.run(run())


def _guest(api: TestClient) -> dict[str, str]:
    token = api.post("/api/v1/auth/guest").json()["token"]
    return bearer(token)


def _applications(api: TestClient, headers: dict[str, str]) -> list[dict[str, str]]:
    response = api.get("/api/v1/applications", headers=headers)
    assert response.status_code == 200
    items: list[dict[str, str]] = response.json()["items"]
    return items


def test_seed_fills_the_guest_account(
    api: TestClient, database_url: str, llm: FakeLLM
) -> None:
    _seed(database_url, llm)
    guest = _guest(api)

    applications = _applications(api, guest)
    assert len(applications) == len(APPLICATIONS)
    by_company = {a["company"]: a for a in applications}
    assert by_company["Mossgate Health"]["status"] == "offer"
    assert by_company["Larkspur Robotics"]["status"] == "saved"
    # Follow-ups are relative to the day of the seed: one due, one overdue.
    assert by_company["Fernhill Software"]["follow_up_on"] == "2026-10-23"
    assert by_company["Oakline Logistics"]["follow_up_on"] == "2026-10-21"
    # Dates are spread over the weeks before the seed.
    created = [datetime.fromisoformat(a["created_at"]) for a in applications]
    assert max(created) <= NOW
    assert min(created) == NOW - timedelta(days=47)

    resume = api.get("/api/v1/resumes/active", headers=guest).json()
    assert resume["filename"] == "jordan-lee-resume.pdf"
    assert llm.embedded == [(chunk_text(RESUME), "document")]
    assert _count(database_url, ResumeChunk) == len(chunk_text(RESUME))
    assert _count(database_url, StatusEvent) == sum(
        len(seed.history) for seed in APPLICATIONS
    )
    assert _count(database_url, FitAnalysis) == sum(
        1 for seed in APPLICATIONS if seed.fit
    )


def test_seeded_evidence_is_quoted_from_the_resume() -> None:
    chunks = chunk_text(RESUME)
    for seed in APPLICATIONS:
        for skill, evidence in seed.fit.matched if seed.fit else []:
            assert any(evidence in chunk for chunk in chunks), skill


def test_analyzing_a_seeded_application_reuses_its_result(
    api: TestClient, database_url: str, llm: FakeLLM
) -> None:
    _seed(database_url, llm)
    guest = _guest(api)
    fernhill = next(
        a for a in _applications(api, guest) if a["company"] == "Fernhill Software"
    )

    response = api.post(f"/api/v1/applications/{fernhill['id']}/analyze", headers=guest)

    assert response.status_code == 200
    analysis = api.get(
        f"/api/v1/analyses/{response.json()['analysis_id']}", headers=guest
    ).json()
    assert analysis["status"] == "done"
    assert analysis["score"] == 84
    assert llm.prompts == []


def test_seeding_again_replaces_only_the_guest_data(
    api: TestClient, database_url: str, llm: FakeLLM, make_token: MakeToken
) -> None:
    _seed(database_url, llm)
    guest = _guest(api)
    user = bearer(make_token("github:1"))
    new = {"company": "Added by a visitor", "role": "Engineer"}
    assert api.post("/api/v1/applications", json=new, headers=guest).is_success
    assert api.post("/api/v1/applications", json=new, headers=user).is_success
    first_id = _applications(api, guest)[0]["id"]

    _seed(database_url, llm, NOW + timedelta(days=1))

    applications = _applications(api, guest)
    assert len(applications) == len(APPLICATIONS)
    assert "Added by a visitor" not in {a["company"] for a in applications}
    assert first_id not in {a["id"] for a in applications}
    fernhill = next(a for a in applications if a["company"] == "Fernhill Software")
    assert fernhill["follow_up_on"] == str(date(2026, 10, 24))
    assert [a["company"] for a in _applications(api, user)] == ["Added by a visitor"]
    assert _count(database_url, ResumeChunk) == len(chunk_text(RESUME))


def test_a_model_outage_keeps_the_old_data(
    api: TestClient, database_url: str, llm: FakeLLM
) -> None:
    _seed(database_url, llm)
    llm.down = True

    with pytest.raises(LLMError):
        _seed(database_url, llm)

    assert len(_applications(api, _guest(api))) == len(APPLICATIONS)
