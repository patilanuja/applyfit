"""Daily analysis limits, counted in Redis to protect the free LLM quota."""

import math
from datetime import UTC, datetime, time, timedelta

from fastapi import status
from redis.asyncio import Redis

from app.errors import CodedHTTPException
from app.models import User

DAILY_ANALYSES = 10
# All guests share one account, so they share this too.
GUEST_DAILY_ANALYSES = 3
COUNTER_TTL_SECONDS = 24 * 60 * 60


def _key(user: User, now: datetime) -> str:
    return f"rl:{user.id}:{now.date().isoformat()}"


async def use_daily_analysis(
    redis: Redis, user: User, now: datetime | None = None
) -> None:
    """Count one analysis for the user today (UTC); raise a 429 over the limit."""
    now = now or datetime.now(UTC)
    key = _key(user, now)
    # The key names the day, so it's only needed for a day. One transaction, so
    # the count is never left without its expiry.
    async with redis.pipeline() as pipe:
        pipe.incr(key)
        pipe.expire(key, COUNTER_TTL_SECONDS)
        count, _ = await pipe.execute()
    limit = GUEST_DAILY_ANALYSES if user.is_guest else DAILY_ANALYSES
    if count <= limit:
        return
    midnight = datetime.combine(now.date() + timedelta(days=1), time(), UTC)
    message = f"You've used all {limit} of today's analyses. More are available "
    message += "after midnight UTC."
    if user.is_guest:
        message += " Sign in with GitHub for 10 a day."
    raise CodedHTTPException(
        status.HTTP_429_TOO_MANY_REQUESTS,
        "rate_limited",
        message,
        headers={"Retry-After": str(math.ceil((midnight - now).total_seconds()))},
    )


async def refund_daily_analysis(
    redis: Redis, user: User, now: datetime | None = None
) -> None:
    """Give back an analysis that was counted but never ran."""
    await redis.decr(_key(user, now or datetime.now(UTC)))
