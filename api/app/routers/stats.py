from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser
from app.db import get_session
from app.schemas.stats import Stats
from app.services.stats import user_stats

router = APIRouter(tags=["stats"])


@router.get("/stats")
async def stats(
    user: CurrentUser, session: Annotated[AsyncSession, Depends(get_session)]
) -> Stats:
    """Applications added per week, response rate and average fit score."""
    return await user_stats(session, user.id, datetime.now(UTC).date())
