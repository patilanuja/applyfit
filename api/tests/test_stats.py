import asyncio
import uuid
from datetime import UTC, date, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db import create_engine, create_sessionmaker
from app.models import AnalysisStatus, FitAnalysis, Resume, User
from app.schemas.stats import Stats
from app.services.guest_seed import seed_guest
from app.services.stats import user_stats
from tests.conftest import MakeToken, bearer
from tests.fake_llm import FakeLLM

# A Friday; its week starts on Monday, Oct 19.
NOW = datetime(2026, 10, 23, 15, 0, tzinfo=UTC)


def _guest_stats(database_url: str, llm: FakeLLM, today: date) -> Stats:
    async def run() -> Stats:
        engine = create_engine(database_url)
        sessionmaker = create_sessionmaker(engine)
        try:
            await seed_guest(sessionmaker, llm, NOW)
            async with sessionmaker() as session:
                guest_id = await session.scalar(select(User.id).where(User.is_guest))
                assert guest_id is not None
                return await user_stats(session, guest_id, today)
        finally:
            await engine.dispose()

    return asyncio.run(run())


def test_stats_of_the_seeded_guest(
    api: TestClient, database_url: str, llm: FakeLLM
) -> None:
    stats = _guest_stats(database_url, llm, NOW.date())

    assert [(w.week_start.isoformat(), w.count) for w in stats.weekly] == [
        ("2026-08-31", 1),
        ("2026-09-07", 1),
        ("2026-09-14", 1),
        ("2026-09-21", 1),
        ("2026-09-28", 1),
        ("2026-10-05", 1),
        ("2026-10-12", 2),
        ("2026-10-19", 1),
    ]
    # Seven applied; an interview, an offer and two rejections answered.
    assert (stats.applied, stats.responded) == (7, 4)
    assert stats.response_rate == 4 / 7
    assert stats.analyzed == 6
    assert stats.average_fit_score == (84 + 61 + 73 + 80 + 90 + 48) / 6


def test_older_applications_drop_out_of_the_weeks(
    api: TestClient, database_url: str, llm: FakeLLM
) -> None:
    stats = _guest_stats(database_url, llm, NOW.date() + timedelta(weeks=4))

    assert [w.count for w in stats.weekly] == [1, 1, 2, 1, 0, 0, 0, 0]
    # The rest isn't limited to those weeks.
    assert stats.applied == 7


def test_later_applications_are_left_out_of_the_weeks(
    api: TestClient, database_url: str, llm: FakeLLM
) -> None:
    # The Sunday before NOW's week: the seeded application on Oct 19 is a day later.
    stats = _guest_stats(database_url, llm, date(2026, 10, 18))

    assert stats.weekly[-1].week_start == date(2026, 10, 12)
    assert stats.weekly[-1].count == 2


def test_stats_of_a_new_user(api: TestClient, make_token: MakeToken) -> None:
    response = api.get("/api/v1/stats", headers=bearer(make_token()))

    assert response.status_code == 200
    body = response.json()
    assert [w["count"] for w in body["weekly"]] == [0] * 8
    # The API's today is in UTC.
    today = datetime.now(UTC).date()
    monday = today - timedelta(days=today.weekday())
    assert body["weekly"][-1]["week_start"] == monday.isoformat()
    assert body["response_rate"] is None
    assert body["average_fit_score"] is None


def test_stats_follow_where_applications_stand_now(
    api: TestClient, make_token: MakeToken
) -> None:
    headers = bearer(make_token())
    ids = [
        api.post(
            "/api/v1/applications",
            json={"company": f"Co {n}", "role": "Engineer"},
            headers=headers,
        ).json()["id"]
        for n in range(4)
    ]
    statuses = ["applied", "interview", "offer", "saved"]
    for application_id, status in zip(ids, statuses, strict=True):
        api.patch(
            f"/api/v1/applications/{application_id}",
            json={"status": status},
            headers=headers,
        )

    body = api.get("/api/v1/stats", headers=headers).json()

    assert body["weekly"][-1]["count"] == 4
    assert (body["applied"], body["responded"]) == (3, 2)

    # Offer and back to Applied: the response it never had is no longer counted.
    api.patch(
        f"/api/v1/applications/{ids[2]}", json={"status": "applied"}, headers=headers
    )

    body = api.get("/api/v1/stats", headers=headers).json()

    assert (body["applied"], body["responded"]) == (3, 1)
    assert body["response_rate"] == 1 / 3


def test_average_uses_each_application_latest_finished_score(
    api: TestClient, make_token: MakeToken, database_url: str
) -> None:
    headers = bearer(make_token())
    first, second = (
        api.post(
            "/api/v1/applications",
            json={"company": name, "role": "Engineer"},
            headers=headers,
        ).json()["id"]
        for name in ("First", "Second")
    )
    user_id = api.get("/api/v1/me", headers=headers).json()["id"]

    async def add_analyses() -> None:
        engine = create_engine(database_url)
        async with create_sessionmaker(engine)() as session:
            resume = Resume(user_id=uuid.UUID(user_id), filename="r", raw_text="")
            session.add(resume)
            await session.flush()
            for application_id, score, status, hours_ago in [
                (first, 40, AnalysisStatus.done, 3),
                (first, 70, AnalysisStatus.done, 2),
                (first, None, AnalysisStatus.failed, 1),
                (second, 90, AnalysisStatus.done, 1),
            ]:
                session.add(
                    FitAnalysis(
                        application_id=uuid.UUID(application_id),
                        resume_id=resume.id,
                        status=status,
                        score=score,
                        created_at=datetime.now(UTC) - timedelta(hours=hours_ago),
                    )
                )
            await session.commit()
        await engine.dispose()

    asyncio.run(add_analyses())

    body = api.get("/api/v1/stats", headers=headers).json()

    assert body["analyzed"] == 2
    assert body["average_fit_score"] == 80


def test_stats_need_a_token(api: TestClient) -> None:
    assert api.get("/api/v1/stats").status_code == 401


def test_stats_are_private(
    api: TestClient, database_url: str, llm: FakeLLM, make_token: MakeToken
) -> None:
    _guest_stats(database_url, llm, NOW.date())

    body = api.get("/api/v1/stats", headers=bearer(make_token())).json()

    assert (body["applied"], body["analyzed"]) == (0, 0)
    assert body["average_fit_score"] is None
