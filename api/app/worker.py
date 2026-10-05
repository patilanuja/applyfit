"""The job worker: a loop in the API process, as Render free has no worker services."""

import asyncio
import logging
from collections.abc import Awaitable, Callable

from redis.asyncio import Redis

from app.queue import dequeue

logger = logging.getLogger(__name__)

# Upstash free caps commands a day; a 30 s wait keeps an idle worker near 2,900.
BLPOP_TIMEOUT_SECONDS = 30
RETRY_DELAY_SECONDS = 5

Handler = Callable[[str], Awaitable[None]]


async def run_worker(
    redis: Redis,
    handle: Handler,
    *,
    timeout: float = BLPOP_TIMEOUT_SECONDS,
    retry_delay: float = RETRY_DELAY_SECONDS,
) -> None:
    """Run jobs one at a time until cancelled.

    A failing job is logged and skipped, and an unreachable Redis is retried, so
    neither stops the loop.
    """
    while True:
        try:
            job_id = await dequeue(redis, timeout)
        except Exception:
            logger.warning(
                "job queue unavailable, retrying in %s s", retry_delay, exc_info=True
            )
            await asyncio.sleep(retry_delay)
            continue
        if job_id is None:
            continue
        try:
            await handle(job_id)
        except Exception:
            logger.exception("job %s failed", job_id)


async def log_job(job_id: str) -> None:
    """A handler that only logs each job."""
    logger.info("job %s received", job_id)
