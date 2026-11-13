from datetime import UTC, datetime

from fastapi import APIRouter

from app.auth import CurrentUser
from app.db import Session
from app.schemas.stats import Stats
from app.services.stats import user_stats

router = APIRouter(tags=["stats"])


@router.get("/stats")
async def stats(user: CurrentUser, session: Session) -> Stats:
    """Applications added per week, response rate and average fit score."""
    return await user_stats(session, user.id, datetime.now(UTC).date())
