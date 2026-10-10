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


async def use_daily_analysis(
    redis: Redis, user: User, now: datetime | None = None
) -> None:
    """Count one analysis for the user today (UTC); raise a 429 over the limit."""
    now = now or datetime.now(UTC)
    key = f"rl:{user.id}:{now.date().isoformat()}"
    count = await redis.incr(key)
    if count == 1:
        # The key names the day, so it's only needed until the day is over.
        await redis.expire(key, COUNTER_TTL_SECONDS)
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
