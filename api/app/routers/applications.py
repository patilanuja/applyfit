import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request, status
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser
from app.db import Session
from app.errors import CodedHTTPException
from app.llm import LLM
from app.models import (
    AnalysisStatus,
    Application,
    ApplicationStatus,
    FitAnalysis,
    Resume,
    StatusEvent,
    User,
)
from app.rate_limit import use_daily_import
from app.schemas.application import (
    ApplicationCreate,
    ApplicationFit,
    ApplicationOut,
    ApplicationPage,
    ApplicationUpdate,
    ImportedJob,
    JobImportRequest,
    StatusChange,
)
from app.services.fit import input_hash
from app.services.job_import import JobImportError, import_job

router = APIRouter(prefix="/applications", tags=["applications"])


async def get_own_application(
    session: AsyncSession, user: User, application_id: uuid.UUID
) -> Application:
    """The user's application; another user's id is a 404, as if it didn't exist."""
    application = await session.scalar(
        select(Application).where(
            Application.id == application_id, Application.user_id == user.id
        )
    )
    if application is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Application not found")
    return application


# The database changes the status and records the status event in one
# function, so both happen or neither does. Its row lock serializes concurrent
# changes; see alembic/versions/a225b6116cf8_change_application_status_function.py.
CHANGE_STATUS = text(
    "SELECT * FROM change_application_status("
    ":user_id, :application_id, CAST(:status AS application_status))"
)


async def change_status(
    session: AsyncSession,
    user: User,
    application_id: uuid.UUID,
    new_status: ApplicationStatus,
) -> Application:
    """The application after the change, which is committed; another user's is a 404."""
    application: Application | None = await session.scalar(
        select(Application)
        .from_statement(CHANGE_STATUS)
        # Overwrite the row if this session already loaded it.
        .execution_options(populate_existing=True),
        {
            "user_id": user.id,
            "application_id": application_id,
            "status": new_status.value,
        },
    )
    if application is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Application not found")
    await session.commit()
    return application


async def _with_fit(
    session: AsyncSession, user: User, applications: list[Application]
) -> list[ApplicationOut]:
    """Each application with its latest fit result that still applies.

    A result applies while the job description and the active resume are the
    ones it was made from, as analyzing again would only copy it.
    """
    resume_id = await session.scalar(
        select(Resume.id).where(Resume.user_id == user.id, Resume.is_active)
    )
    keys = {
        a.id: input_hash(resume_id, a.job_description)
        for a in applications
        if resume_id is not None and a.job_description
    }
    fits: dict[uuid.UUID, ApplicationFit] = {}
    if keys:
        rows = await session.execute(
            select(
                FitAnalysis.id,
                FitAnalysis.application_id,
                FitAnalysis.input_hash,
                FitAnalysis.score,
            )
            .where(
                FitAnalysis.application_id.in_(keys),
                FitAnalysis.input_hash.in_(keys.values()),
                FitAnalysis.status == AnalysisStatus.done,
            )
            .order_by(FitAnalysis.created_at)
        )
        # Oldest first, so the newest result for an application is kept.
        for analysis_id, application_id, key, score in rows:
            if key == keys[application_id] and score is not None:
                fits[application_id] = ApplicationFit(
                    analysis_id=analysis_id, score=score
                )
    return [
        ApplicationOut.model_validate(a).model_copy(update={"fit": fits.get(a.id)})
        for a in applications
    ]


@router.get("")
async def list_applications(
    user: CurrentUser,
    session: Session,
    status_: Annotated[ApplicationStatus | None, Query(alias="status")] = None,
    # No NUL characters, which Postgres can't compare against.
    q: Annotated[str | None, Query(max_length=255, pattern=r"^[^\x00]*$")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ApplicationPage:
    """The user's applications, newest first, filtered by status and search text."""
    query = select(Application).where(Application.user_id == user.id)
    if status_ is not None:
        query = query.where(Application.status == status_)
    q = q.strip() if q else None
    if q:
        # Case-insensitive substring match; % and _ in q are matched literally.
        query = query.where(
            or_(
                Application.company.icontains(q, autoescape=True),
                Application.role.icontains(q, autoescape=True),
            )
        )
    total = await session.scalar(select(func.count()).select_from(query.subquery()))
    result = await session.scalars(
        query.order_by(Application.created_at.desc(), Application.id)
        .limit(limit)
        .offset(offset)
    )
    return ApplicationPage(
        items=await _with_fit(session, user, list(result)),
        total=total or 0,
        limit=limit,
        offset=offset,
    )


@router.post("", response_model=ApplicationOut, status_code=status.HTTP_201_CREATED)
async def create_application(
    body: ApplicationCreate, user: CurrentUser, session: Session
) -> Application:
    application = Application(user_id=user.id, **body.model_dump())
    session.add(application)
    await session.flush()
    session.add(StatusEvent(application_id=application.id, to_status=body.status))
    await session.commit()
    # Load the timestamps the database filled in.
    await session.refresh(application)
    return application


@router.post("/import")
async def import_application(
    body: JobImportRequest, user: CurrentUser, request: Request, llm: LLM
) -> ImportedJob:
    """Read a job posting from its link, to fill a new application with.

    Nothing is saved. Imports count toward a daily limit, which is lower for the
    guest account.
    """
    redis: Redis = request.app.state.redis
    try:
        await use_daily_import(redis, user)
    except RedisError:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Job imports are unavailable. Try again later.",
        ) from None
    try:
        return await import_job(llm, body.url)
    except JobImportError as exc:
        raise CodedHTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "import_failed", str(exc)
        ) from exc


@router.patch("/{application_id}")
async def update_application(
    application_id: uuid.UUID,
    body: ApplicationUpdate,
    user: CurrentUser,
    session: Session,
) -> ApplicationOut:
    """Change only the fields sent; a new status is logged as a status event."""
    application = await get_own_application(session, user, application_id)
    changes = body.model_dump(exclude_unset=True)
    new_status = changes.pop("status", None)
    for field, value in changes.items():
        setattr(application, field, value)
    if new_status is not None:
        # The other fields are flushed first, in the same transaction.
        await change_status(session, user, application_id, new_status)
    else:
        await session.commit()
    await session.refresh(application)
    # A new job description makes the old result stale; the response says so.
    [out] = await _with_fit(session, user, [application])
    return out


@router.post("/{application_id}/status")
async def change_application_status(
    application_id: uuid.UUID,
    body: StatusChange,
    user: CurrentUser,
    session: Session,
) -> ApplicationOut:
    """Move the application to a status; the change is logged as a status event."""
    application = await change_status(session, user, application_id, body.status)
    [out] = await _with_fit(session, user, [application])
    return out


@router.delete("/{application_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_application(
    application_id: uuid.UUID, user: CurrentUser, session: Session
) -> None:
    application = await get_own_application(session, user, application_id)
    await session.delete(application)
    await session.commit()
