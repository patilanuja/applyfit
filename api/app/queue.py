"""Fit analysis jobs on a Redis list: the API pushes ids, the worker pops them."""

from redis.asyncio import Redis

QUEUE_KEY = "queue:fit_analyses"


async def enqueue(redis: Redis, job_id: str) -> None:
    await redis.rpush(QUEUE_KEY, job_id)


async def queued(redis: Redis) -> list[str]:
    """The ids of the jobs waiting, oldest first."""
    items = await redis.lrange(QUEUE_KEY, 0, -1)
    return [item.decode() if isinstance(item, bytes) else item for item in items]


async def dequeue(redis: Redis, timeout: float) -> str | None:
    """Wait up to `timeout` seconds for the oldest job id; None if none came.

    The client's socket timeout must be longer than `timeout`, or the wait is cut short.
    """
    item = await redis.blpop([QUEUE_KEY], timeout=timeout)
    if item is None:
        return None
    _, job_id = item
    return job_id.decode() if isinstance(job_id, bytes) else str(job_id)
