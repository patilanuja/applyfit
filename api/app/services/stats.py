"""The numbers on the stats page, for one user."""

import uuid
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import distinct, func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    AnalysisStatus,
    Application,
    ApplicationStatus,
    FitAnalysis,
    StatusEvent,
)
from app.schemas.stats import Stats, WeekCount

WEEKS = 8
# Any answer counts, a rejection too: the opposite of a response is silence.
RESPONSES = (
    ApplicationStatus.interview,
    ApplicationStatus.offer,
    ApplicationStatus.rejected,
)


async def user_stats(session: AsyncSession, user_id: uuid.UUID, today: date) -> Stats:
    """Weekly counts up to the week of `today`, response rate and average fit."""
    this_week = today - timedelta(days=today.weekday())
    weeks = [this_week - timedelta(weeks=n) for n in reversed(range(WEEKS))]
    since = datetime.combine(weeks[0], time(), UTC)
    # Bounded at the end too: a later application, from a clock ahead of the
    # API's, has no week to count it in.
    until = datetime.combine(this_week + timedelta(weeks=1), time(), UTC)
    created = await session.scalars(
        select(Application.created_at).where(
            Application.user_id == user_id,
            Application.created_at >= since,
            Application.created_at < until,
        )
    )
    counts = dict.fromkeys(weeks, 0)
    for created_at in created:
        day = created_at.astimezone(UTC).date()
        counts[day - timedelta(days=day.weekday())] += 1

    # From the status history, so an application that moved on still counts.
    applied, responded = (
        await session.execute(
            select(
                func.count(distinct(StatusEvent.application_id)).filter(
                    StatusEvent.to_status != ApplicationStatus.saved
                ),
                func.count(distinct(StatusEvent.application_id)).filter(
                    StatusEvent.to_status.in_(RESPONSES)
                ),
            )
            .join(Application)
            .where(Application.user_id == user_id)
        )
    ).one()

    latest = (
        select(FitAnalysis.score)
        .join(Application)
        .where(
            Application.user_id == user_id,
            FitAnalysis.status == AnalysisStatus.done,
        )
        .ext(distinct_on(FitAnalysis.application_id))
        .order_by(FitAnalysis.application_id, FitAnalysis.created_at.desc())
        .subquery()
    )
    analyzed, average = (
        await session.execute(select(func.count(), func.avg(latest.c.score)))
    ).one()

    return Stats(
        weekly=[WeekCount(week_start=week, count=counts[week]) for week in weeks],
        applied=applied,
        responded=responded,
        response_rate=responded / applied if applied else None,
        analyzed=analyzed,
        average_fit_score=float(average) if average is not None else None,
    )
