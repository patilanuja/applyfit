import asyncio
from collections.abc import Awaitable
from typing import Any

from fastapi import APIRouter, Request, Response, status
from redis.asyncio import Redis
from sqlalchemy import text

from app.db import Session
from app.schemas.health import CheckStatus, Health

router = APIRouter(tags=["health"])

CHECK_TIMEOUT_SECONDS = 2


async def _check(probe: Awaitable[Any]) -> CheckStatus:
    try:
        async with asyncio.timeout(CHECK_TIMEOUT_SECONDS):
            await probe
    except Exception:
        return "down"
    return "ok"


@router.get(
    "/health",
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": Health}},
)
async def health(
    request: Request,
    response: Response,
    session: Session,
) -> Health:
    """Liveness check for Render and the keep-warm ping; 503 if a dependency is down."""
    redis: Redis = request.app.state.redis
    db_status = await _check(session.execute(text("SELECT 1")))
    redis_status = await _check(redis.ping())
    ok = db_status == "ok" and redis_status == "ok"
    if not ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return Health(status="ok" if ok else "degraded", db=db_status, redis=redis_status)
