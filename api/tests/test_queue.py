import asyncio
import time

from redis.asyncio import Redis

from app.queue import dequeue, enqueue


async def _empty_redis(redis_url: str) -> Redis:
    redis = Redis.from_url(redis_url)
    await redis.flushdb()
    return redis


def test_jobs_come_out_in_the_order_they_went_in(redis_url: str) -> None:
    async def run() -> list[str | None]:
        async with await _empty_redis(redis_url) as redis:
            await enqueue(redis, "a")
            await enqueue(redis, "b")
            return [await dequeue(redis, timeout=1) for _ in range(2)]

    assert asyncio.run(run()) == ["a", "b"]


def test_dequeue_returns_none_when_no_job_comes(redis_url: str) -> None:
    async def run() -> str | None:
        async with await _empty_redis(redis_url) as redis:
            return await dequeue(redis, timeout=0.2)

    started = time.monotonic()
    assert asyncio.run(run()) is None
    assert time.monotonic() - started >= 0.2


def test_dequeue_wakes_up_when_a_job_arrives(redis_url: str) -> None:
    async def run() -> str | None:
        async with (
            await _empty_redis(redis_url) as consumer,
            Redis.from_url(redis_url) as producer,
        ):
            waiting = asyncio.create_task(dequeue(consumer, timeout=5))
            await asyncio.sleep(0.1)
            await enqueue(producer, "late")
            return await waiting

    started = time.monotonic()
    assert asyncio.run(run()) == "late"
    assert time.monotonic() - started < 5
