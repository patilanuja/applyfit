import logging
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser
from app.db import get_session
from app.models import AnalysisStatus, Application, FitAnalysis, Resume
from app.queue import enqueue
from app.routers.applications import _get_own
from app.schemas.analysis import AnalysisQueued, FitAnalysisOut

router = APIRouter(tags=["analyses"])

Session = Annotated[AsyncSession, Depends(get_session)]

logger = logging.getLogger(__name__)

QUEUE_DOWN = "The job queue is unavailable. Try again later."


@router.post(
    "/applications/{application_id}/analyze",
    status_code=status.HTTP_202_ACCEPTED,
)
async def analyze_application(
    application_id: uuid.UUID, user: CurrentUser, session: Session, request: Request
) -> AnalysisQueued:
    """Queue a fit analysis of the application against the active resume.

    Poll GET /analyses/{analysis_id} for its status and result.
    """
    application = await _get_own(session, user, application_id)
    if not application.job_description:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Add a job description to analyze this application",
        )
    resume_id = await session.scalar(
        select(Resume.id).where(Resume.user_id == user.id, Resume.is_active)
    )
    if resume_id is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Upload a resume to analyze this application",
        )
    analysis = FitAnalysis(
        application_id=application.id,
        resume_id=resume_id,
        status=AnalysisStatus.queued,
    )
    session.add(analysis)
    # Committed before it's queued, so the worker always finds the row.
    await session.commit()
    redis: Redis = request.app.state.redis
    try:
        await enqueue(redis, str(analysis.id))
    except RedisError:
        logger.warning("could not queue analysis %s", analysis.id, exc_info=True)
        analysis.status = AnalysisStatus.failed
        analysis.error = QUEUE_DOWN
        await session.commit()
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, QUEUE_DOWN) from None
    return AnalysisQueued(analysis_id=analysis.id, status=analysis.status)


@router.get("/analyses/{analysis_id}", response_model=FitAnalysisOut)
async def get_analysis(
    analysis_id: uuid.UUID, user: CurrentUser, session: Session
) -> FitAnalysis:
    """An analysis's status, and its result once it's done."""
    analysis = await session.scalar(
        select(FitAnalysis)
        .join(Application)
        .where(FitAnalysis.id == analysis_id, Application.user_id == user.id)
    )
    if analysis is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Analysis not found")
    return analysis
