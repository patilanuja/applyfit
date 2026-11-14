import logging
import uuid
from contextlib import suppress
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser
from app.db import get_session
from app.models import AnalysisStatus, Application, FitAnalysis, Resume
from app.queue import enqueue
from app.rate_limit import refund_daily_analysis, use_daily_analysis
from app.routers.applications import _get_own
from app.schemas.analysis import AnalysisCreated, FitAnalysisOut
from app.services.fit import input_hash

router = APIRouter(tags=["analyses"])

Session = Annotated[AsyncSession, Depends(get_session)]

logger = logging.getLogger(__name__)

QUEUE_DOWN = "The job queue is unavailable. Try again later."


@router.post(
    "/applications/{application_id}/analyze",
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        status.HTTP_200_OK: {
            "model": AnalysisCreated,
            "description": "Done already, from a cached result",
        }
    },
)
async def analyze_application(
    application_id: uuid.UUID,
    user: CurrentUser,
    session: Session,
    request: Request,
    response: Response,
) -> AnalysisCreated:
    """Queue a fit analysis of the application against the active resume.

    Poll GET /analyses/{analysis_id} for its status and result. If this resume
    was already analyzed against the same job description, the result is copied
    and the analysis is done at once, with no LLM call. Other analyses count
    toward a daily limit: 10 a day, or 3 for the guest account.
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
    key = input_hash(resume_id, application.job_description)
    cached = await session.scalar(
        select(FitAnalysis)
        .where(FitAnalysis.input_hash == key, FitAnalysis.status == AnalysisStatus.done)
        .order_by(FitAnalysis.created_at.desc())
        .limit(1)
    )
    if cached is not None:
        analysis = FitAnalysis(
            application_id=application.id,
            resume_id=resume_id,
            input_hash=key,
            status=AnalysisStatus.done,
            score=cached.score,
            matched_skills=cached.matched_skills,
            missing_skills=cached.missing_skills,
            suggested_bullets=cached.suggested_bullets,
            model=cached.model,
            latency_ms=0,
        )
        session.add(analysis)
        await session.commit()
        response.status_code = status.HTTP_200_OK
        return AnalysisCreated(analysis_id=analysis.id, status=analysis.status)

    # Asked again while it's still waiting or running: that analysis, not another.
    pending = await session.scalar(
        select(FitAnalysis).where(
            FitAnalysis.application_id == application.id,
            FitAnalysis.input_hash == key,
            FitAnalysis.status.in_([AnalysisStatus.queued, AnalysisStatus.running]),
        )
    )
    if pending is not None:
        return AnalysisCreated(analysis_id=pending.id, status=pending.status)

    # Counted only now: a cached result costs no LLM call.
    redis: Redis = request.app.state.redis
    try:
        await use_daily_analysis(redis, user)
    except RedisError:
        logger.warning("could not check the rate limit", exc_info=True)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, QUEUE_DOWN) from None

    analysis = FitAnalysis(
        application_id=application.id,
        resume_id=resume_id,
        input_hash=key,
        status=AnalysisStatus.queued,
    )
    session.add(analysis)
    # Committed before it's queued, so the worker always finds the row.
    await session.commit()
    try:
        await enqueue(redis, str(analysis.id))
    except RedisError:
        logger.warning("could not queue analysis %s", analysis.id, exc_info=True)
        analysis.status = AnalysisStatus.failed
        analysis.error = QUEUE_DOWN
        await session.commit()
        # Redis is likely down for this too; then the count stays used.
        with suppress(RedisError):
            await refund_daily_analysis(redis, user)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, QUEUE_DOWN) from None
    return AnalysisCreated(analysis_id=analysis.id, status=analysis.status)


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
