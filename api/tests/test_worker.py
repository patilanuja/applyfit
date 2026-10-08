import asyncio
import time
import uuid

import pytest
from fastapi.testclient import TestClient
from redis.asyncio import Redis

from app.config import Settings
from app.main import create_app
from app.queue import QUEUE_KEY, enqueue
from app.worker import run_worker

UNREACHABLE_REDIS = "redis://127.0.0.1:1/0"


async def _work_through(
    redis_url: str, jobs: list[str], fail_on: str = ""
) -> list[str]:
    """Queue `jobs`, run a worker until it has been handed all of them, then stop it."""
    handled: list[str] = []
    all_handled = asyncio.Event()

    async def handle(job_id: str) -> None:
        handled.append(job_id)
        if len(handled) == len(jobs):
            all_handled.set()
        if job_id == fail_on:
            raise RuntimeError("job failed")

    async with Redis.from_url(redis_url) as redis:
        await redis.flushdb()
        for job_id in jobs:
            await enqueue(redis, job_id)
        worker = asyncio.create_task(run_worker(redis, handle, timeout=0.1))
        await asyncio.wait_for(all_handled.wait(), timeout=5)
        worker.cancel()
    return handled


def test_worker_runs_jobs_in_order(redis_url: str) -> None:
    assert asyncio.run(_work_through(redis_url, ["a", "b", "c"])) == ["a", "b", "c"]


def test_a_failing_job_does_not_stop_the_worker(
    redis_url: str, caplog: pytest.LogCaptureFixture
) -> None:
    handled = asyncio.run(_work_through(redis_url, ["bad", "good"], fail_on="bad"))
    assert handled == ["bad", "good"]
    assert "job bad failed" in caplog.text


def test_worker_keeps_retrying_while_redis_is_down(
    caplog: pytest.LogCaptureFixture,
) -> None:
    async def handle(job_id: str) -> None:
        raise AssertionError("no job can arrive")

    async def run() -> bool:
        async with Redis.from_url(UNREACHABLE_REDIS) as redis:
            worker = asyncio.create_task(run_worker(redis, handle, retry_delay=0.01))
            await asyncio.sleep(0.3)
            still_running = not worker.done()
            worker.cancel()
        return still_running

    assert asyncio.run(run())
    assert caplog.text.count("job queue unavailable") > 1


def _queue_length(redis_url: str) -> int:
    async def run() -> int:
        async with Redis.from_url(redis_url) as redis:
            return int(await redis.llen(QUEUE_KEY))

    return asyncio.run(run())


def _flush_and_enqueue(redis_url: str, job_id: str) -> None:
    async def run() -> None:
        async with Redis.from_url(redis_url) as redis:
            await redis.flushdb()
            await enqueue(redis, job_id)

    asyncio.run(run())


def test_app_runs_queued_jobs(
    settings: Settings,
    redis_url: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    job_id = uuid.uuid4()
    handled: list[uuid.UUID] = []

    async def run_analysis(
        sessionmaker: object, llm: object, analysis_id: uuid.UUID
    ) -> None:
        handled.append(analysis_id)

    monkeypatch.setattr("app.main.run_analysis", run_analysis)
    _flush_and_enqueue(redis_url, str(job_id))
    app_settings = settings.model_copy(
        update={"redis_url": redis_url, "run_worker": True}
    )
    with TestClient(create_app(app_settings)):
        deadline = time.monotonic() + 5
        while not handled and time.monotonic() < deadline:
            time.sleep(0.05)
    assert handled == [job_id]


def test_app_with_the_worker_off_leaves_jobs_queued(
    settings: Settings, redis_url: str
) -> None:
    _flush_and_enqueue(redis_url, "job-1")
    with TestClient(create_app(settings.model_copy(update={"redis_url": redis_url}))):
        time.sleep(0.2)
    assert _queue_length(redis_url) == 1
