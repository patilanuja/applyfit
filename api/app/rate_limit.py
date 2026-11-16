"""Daily limits, counted in Redis to protect the free LLM quota."""

import math
from datetime import UTC, datetime, time, timedelta

from fastapi import status
from redis.asyncio import Redis

from app.errors import CodedHTTPException
from app.models import User

DAILY_ANALYSES = 10
# All guests share one account, so they share this too.
GUEST_DAILY_ANALYSES = 3
# Reading a job's link fetches a page and may ask the model once.
DAILY_IMPORTS = 20
GUEST_DAILY_IMPORTS = 10
COUNTER_TTL_SECONDS = 24 * 60 * 60


def _key(prefix: str, user: User, now: datetime) -> str:
    return f"{prefix}:{user.id}:{now.date().isoformat()}"


async def _use(
    redis: Redis,
    user: User,
    now: datetime | None,
    *,
    prefix: str,
    what: str,
    limit: int,
    guest_limit: int,
) -> None:
    """Count one use for the user today (UTC); raise a 429 over the limit."""
    now = now or datetime.now(UTC)
    key = _key(prefix, user, now)
    # The key names the day, so it's only needed for a day. One transaction, so
    # the count is never left without its expiry.
    async with redis.pipeline() as pipe:
        pipe.incr(key)
        pipe.expire(key, COUNTER_TTL_SECONDS)
        count, _ = await pipe.execute()
    allowed = guest_limit if user.is_guest else limit
    if count <= allowed:
        return
    midnight = datetime.combine(now.date() + timedelta(days=1), time(), UTC)
    message = (
        f"You've used all {allowed} of today's {what}. "
        "More are available after midnight UTC."
    )
    if user.is_guest:
        message += f" Sign in with GitHub for {limit} a day."
    raise CodedHTTPException(
        status.HTTP_429_TOO_MANY_REQUESTS,
        "rate_limited",
        message,
        headers={"Retry-After": str(math.ceil((midnight - now).total_seconds()))},
    )


async def use_daily_analysis(
    redis: Redis, user: User, now: datetime | None = None
) -> None:
    """Count one analysis for the user today (UTC); raise a 429 over the limit."""
    await _use(
        redis,
        user,
        now,
        prefix="rl",
        what="analyses",
        limit=DAILY_ANALYSES,
        guest_limit=GUEST_DAILY_ANALYSES,
    )


async def refund_daily_analysis(
    redis: Redis, user: User, now: datetime | None = None
) -> None:
    """Give back an analysis that was counted but never ran."""
    await redis.decr(_key("rl", user, now or datetime.now(UTC)))


async def use_daily_import(
    redis: Redis, user: User, now: datetime | None = None
) -> None:
    """Count one job import for the user today (UTC); raise a 429 over the limit."""
    await _use(
        redis,
        user,
        now,
        prefix="rl:import",
        what="job imports",
        limit=DAILY_IMPORTS,
        guest_limit=GUEST_DAILY_IMPORTS,
    )
