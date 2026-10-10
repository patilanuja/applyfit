import asyncio
import uuid
from datetime import UTC, datetime

import pytest
from redis.asyncio import Redis

from app.errors import CodedHTTPException
from app.models import User
from app.rate_limit import use_daily_analysis

NOW = datetime(2026, 10, 10, 22, 0, 0, tzinfo=UTC)


def _user(is_guest: bool = False) -> User:
    return User(id=uuid.uuid4(), is_guest=is_guest)


def _use(
    redis_url: str, user: User, times: int, now: datetime = NOW
) -> list[CodedHTTPException | None]:
    """Use an analysis `times` times; what each attempt raised, if anything."""

    async def run() -> list[CodedHTTPException | None]:
        results: list[CodedHTTPException | None] = []
        async with Redis.from_url(redis_url) as redis:
            for _ in range(times):
                try:
                    await use_daily_analysis(redis, user, now)
                    results.append(None)
                except CodedHTTPException as exc:
                    results.append(exc)
        return results

    return asyncio.run(run())


@pytest.fixture(autouse=True)
def _empty_redis(redis_url: str) -> None:
    async def run() -> None:
        async with Redis.from_url(redis_url) as redis:
            await redis.flushdb()

    asyncio.run(run())


def test_a_user_gets_ten_analyses_a_day(redis_url: str) -> None:
    results = _use(redis_url, _user(), 11)

    assert results[:10] == [None] * 10
    refused = results[10]
    assert refused is not None
    assert refused.status_code == 429
    assert refused.code == "rate_limited"
    assert refused.detail == (
        "You've used all 10 of today's analyses. More are available after midnight UTC."
    )
    # Two hours from 22:00 UTC to midnight.
    assert refused.headers == {"Retry-After": "7200"}


def test_the_guest_gets_three_and_is_told_to_sign_in(redis_url: str) -> None:
    results = _use(redis_url, _user(is_guest=True), 4)

    assert results[:3] == [None] * 3
    refused = results[3]
    assert refused is not None
    assert refused.detail == (
        "You've used all 3 of today's analyses. More are available after "
        "midnight UTC. Sign in with GitHub for 10 a day."
    )


def test_each_user_has_their_own_count(redis_url: str) -> None:
    _use(redis_url, _user(), 10)
    assert _use(redis_url, _user(), 1) == [None]


def test_the_count_starts_again_the_next_day(redis_url: str) -> None:
    user = _user()
    _use(redis_url, user, 11)
    assert _use(redis_url, user, 1, now=datetime(2026, 10, 11, tzinfo=UTC)) == [None]


def test_the_counter_expires_within_a_day(redis_url: str) -> None:
    user = _user()
    _use(redis_url, user, 2)

    async def ttl() -> int:
        async with Redis.from_url(redis_url) as redis:
            return int(await redis.ttl(f"rl:{user.id}:2026-10-10"))

    assert 0 < asyncio.run(ttl()) <= 24 * 60 * 60
