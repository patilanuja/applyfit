import asyncio
import json
import time
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import Settings
from app.main import create_app
from app.models import FitAnalysis
from app.queue import QUEUE_KEY
from tests.conftest import MakeToken, bearer
from tests.fake_llm import FakeLLM
from tests.pdf import make_pdf
from tests.test_fit import FIT, JOB_DESCRIPTION, REQUIREMENTS

UNREACHABLE_REDIS = "redis://127.0.0.1:1/0"


def _flush(redis_url: str) -> None:
    async def run() -> None:
        async with Redis.from_url(redis_url) as redis:
            await redis.flushdb()

    asyncio.run(run())


def _queued(redis_url: str) -> list[str]:
    async def run() -> list[str]:
        async with Redis.from_url(redis_url) as redis:
            items = await redis.lrange(QUEUE_KEY, 0, -1)
            return [
                item.decode() if isinstance(item, bytes) else item for item in items
            ]

    return asyncio.run(run())


@pytest.fixture
def queue_settings(db_settings: Settings, redis_url: str) -> Settings:
    """The test database and an empty test Redis."""
    _flush(redis_url)
    return db_settings.model_copy(update={"redis_url": redis_url})


@pytest.fixture
def api(queue_settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(queue_settings)) as c:
        yield c


@pytest.fixture
def auth(make_token: MakeToken) -> dict[str, str]:
    return bearer(make_token("github:1"))


def _application(
    api: TestClient, auth: dict[str, str], job_description: str | None = JOB_DESCRIPTION
) -> str:
    body = {"company": "Acme", "role": "Engineer", "job_description": job_description}
    response = api.post("/api/v1/applications", json=body, headers=auth)
    assert response.status_code == 201, response.text
    application_id: str = response.json()["id"]
    return application_id


def _upload_resume(api: TestClient, auth: dict[str, str]) -> str:
    pdf = make_pdf("Built Python services on Postgres\nTuned Postgres queries")
    response = api.post(
        "/api/v1/resumes",
        files={"file": ("cv.pdf", pdf, "application/pdf")},
        headers=auth,
    )
    assert response.status_code == 201, response.text
    resume_id: str = response.json()["id"]
    return resume_id


def _analyze(api: TestClient, auth: dict[str, str], application_id: str) -> Any:
    return api.post(f"/api/v1/applications/{application_id}/analyze", headers=auth)


def test_analyze_queues_an_analysis(
    api: TestClient, auth: dict[str, str], redis_url: str
) -> None:
    resume_id = _upload_resume(api, auth)
    application_id = _application(api, auth)

    response = _analyze(api, auth, application_id)

    assert response.status_code == 202
    queued = response.json()
    assert queued["status"] == "queued"
    assert _queued(redis_url) == [queued["analysis_id"]]
    analysis = api.get(f"/api/v1/analyses/{queued['analysis_id']}", headers=auth)
    assert analysis.status_code == 200
    assert analysis.json() | {"created_at": None} == {
        "id": queued["analysis_id"],
        "application_id": application_id,
        "resume_id": resume_id,
        "status": "queued",
        "score": None,
        "matched_skills": None,
        "missing_skills": None,
        "suggested_bullets": None,
        "model": None,
        "latency_ms": None,
        "error": None,
        "created_at": None,
    }


def test_analyze_needs_a_job_description(
    api: TestClient, auth: dict[str, str], redis_url: str
) -> None:
    _upload_resume(api, auth)
    application_id = _application(api, auth, job_description=None)

    response = _analyze(api, auth, application_id)

    assert response.status_code == 422
    assert response.json()["error"]["message"] == (
        "Add a job description to analyze this application"
    )
    assert _queued(redis_url) == []


def test_analyze_needs_a_resume(
    api: TestClient, auth: dict[str, str], redis_url: str
) -> None:
    application_id = _application(api, auth)

    response = _analyze(api, auth, application_id)

    assert response.status_code == 422
    assert response.json()["error"]["message"] == (
        "Upload a resume to analyze this application"
    )
    assert _queued(redis_url) == []


def test_analyses_are_private(
    api: TestClient, auth: dict[str, str], make_token: MakeToken
) -> None:
    _upload_resume(api, auth)
    application_id = _application(api, auth)
    analysis_id = _analyze(api, auth, application_id).json()["analysis_id"]
    other = bearer(make_token("github:2"))
    _upload_resume(api, other)

    assert _analyze(api, other, application_id).status_code == 404
    assert api.get(f"/api/v1/analyses/{analysis_id}", headers=other).status_code == 404


def test_unknown_analysis(api: TestClient, auth: dict[str, str]) -> None:
    response = api.get(
        "/api/v1/analyses/00000000-0000-0000-0000-000000000000", headers=auth
    )
    assert response.status_code == 404
    assert response.json()["error"]["message"] == "Analysis not found"


def test_analyze_requires_sign_in(api: TestClient) -> None:
    response = _analyze(api, {}, "00000000-0000-0000-0000-000000000000")
    assert response.status_code == 401


def _statuses_and_errors(database_url: str) -> list[tuple[str, str | None]]:
    async def run() -> list[tuple[str, str | None]]:
        engine = create_async_engine(database_url)
        async with engine.connect() as conn:
            rows = await conn.execute(select(FitAnalysis.status, FitAnalysis.error))
            found = [(str(status), error) for status, error in rows]
        await engine.dispose()
        return found

    return asyncio.run(run())


def test_an_analysis_that_cannot_be_queued_is_marked_failed(
    queue_settings: Settings, auth: dict[str, str], database_url: str
) -> None:
    settings = queue_settings.model_copy(update={"redis_url": UNREACHABLE_REDIS})
    with TestClient(create_app(settings)) as api:
        _upload_resume(api, auth)
        application_id = _application(api, auth)

        response = _analyze(api, auth, application_id)

        assert response.status_code == 503
        assert response.json()["error"]["message"] == (
            "The job queue is unavailable. Try again later."
        )
    assert _statuses_and_errors(database_url) == [
        ("failed", "The job queue is unavailable. Try again later.")
    ]


@pytest.fixture
def worker_api(queue_settings: Settings) -> Iterator[TestClient]:
    """A client for an app whose worker runs analyses with the fake LLM."""
    settings = queue_settings.model_copy(update={"run_worker": True})
    with TestClient(create_app(settings)) as c:
        yield c


def _finished(api: TestClient, auth: dict[str, str], analysis_id: str) -> Any:
    """Poll the analysis until it's done or failed."""
    deadline = time.monotonic() + 5
    while True:
        analysis = api.get(f"/api/v1/analyses/{analysis_id}", headers=auth).json()
        if analysis["status"] in ("done", "failed") or time.monotonic() > deadline:
            return analysis
        time.sleep(0.05)


def _analyze_and_wait(
    api: TestClient, auth: dict[str, str], application_id: str
) -> Any:
    response = _analyze(api, auth, application_id)
    assert response.status_code == 202, response.text
    return _finished(api, auth, response.json()["analysis_id"])


def test_a_queued_analysis_runs_to_a_result(
    worker_api: TestClient, auth: dict[str, str], llm: FakeLLM
) -> None:
    llm.replies = [json.dumps(REQUIREMENTS), json.dumps(FIT)]
    _upload_resume(worker_api, auth)

    analysis = _analyze_and_wait(worker_api, auth, _application(worker_api, auth))

    assert analysis["status"] == "done"
    assert analysis["score"] == 72
    assert analysis["matched_skills"] == FIT["matched_skills"]
    assert analysis["suggested_bullets"] == ["One", "Two", "Three"]


def test_the_same_resume_and_job_description_reuse_the_result(
    worker_api: TestClient, auth: dict[str, str], llm: FakeLLM, redis_url: str
) -> None:
    llm.replies = [json.dumps(REQUIREMENTS), json.dumps(FIT)]
    _upload_resume(worker_api, auth)
    first = _analyze_and_wait(worker_api, auth, _application(worker_api, auth))
    prompts = len(llm.prompts)

    # Another application with the same job description.
    response = _analyze(worker_api, auth, _application(worker_api, auth))

    assert response.status_code == 200
    assert response.json()["status"] == "done"
    second = _finished(worker_api, auth, response.json()["analysis_id"])
    for field in ("score", "matched_skills", "missing_skills", "suggested_bullets"):
        assert second[field] == first[field]
    assert second["id"] != first["id"]
    assert len(llm.prompts) == prompts
    assert _queued(redis_url) == []


@pytest.mark.parametrize("change", ["job description", "resume"])
def test_a_different_input_is_analyzed_again(
    worker_api: TestClient, auth: dict[str, str], llm: FakeLLM, change: str
) -> None:
    llm.replies = [json.dumps(REQUIREMENTS), json.dumps(FIT)] * 2
    _upload_resume(worker_api, auth)
    application_id = _application(worker_api, auth)
    _analyze_and_wait(worker_api, auth, application_id)

    if change == "resume":
        _upload_resume(worker_api, auth)
    else:
        application_id = _application(worker_api, auth, JOB_DESCRIPTION + " Go too.")

    assert _analyze_and_wait(worker_api, auth, application_id)["status"] == "done"
    assert llm.replies == []


def test_a_failed_analysis_is_not_reused(
    worker_api: TestClient, auth: dict[str, str], llm: FakeLLM
) -> None:
    _upload_resume(worker_api, auth)
    application_id = _application(worker_api, auth)
    llm.down = True
    assert _analyze_and_wait(worker_api, auth, application_id)["status"] == "failed"

    llm.down = False
    llm.replies = [json.dumps(REQUIREMENTS), json.dumps(FIT)]
    assert _analyze_and_wait(worker_api, auth, application_id)["status"] == "done"
