import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser
from app.db import get_session
from app.models import Application, ApplicationStatus, StatusEvent, User
from app.schemas.application import (
    ApplicationCreate,
    ApplicationOut,
    ApplicationPage,
    ApplicationUpdate,
)

router = APIRouter(prefix="/applications", tags=["applications"])

Session = Annotated[AsyncSession, Depends(get_session)]


async def _get_own(
    session: AsyncSession,
    user: User,
    application_id: uuid.UUID,
    *,
    for_update: bool = False,
) -> Application:
    """The user's application; another user's id is a 404, as if it didn't exist.

    for_update locks the row until commit, so concurrent updates run one at a time.
    """
    query = select(Application).where(
        Application.id == application_id, Application.user_id == user.id
    )
    if for_update:
        query = query.with_for_update()
    application = await session.scalar(query)
    if application is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Application not found")
    return application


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
        items=[ApplicationOut.model_validate(a) for a in result],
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


@router.patch("/{application_id}", response_model=ApplicationOut)
async def update_application(
    application_id: uuid.UUID,
    body: ApplicationUpdate,
    user: CurrentUser,
    session: Session,
) -> Application:
    """Change only the fields sent; a new status is logged as a status event."""
    # Locked, so two status changes at once both see the status they change from.
    application = await _get_own(session, user, application_id, for_update=True)
    changes = body.model_dump(exclude_unset=True)
    if "status" in changes and changes["status"] != application.status:
        session.add(
            StatusEvent(
                application_id=application.id,
                from_status=application.status,
                to_status=changes["status"],
            )
        )
    for field, value in changes.items():
        setattr(application, field, value)
    await session.commit()
    await session.refresh(application)
    return application


@router.delete("/{application_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_application(
    application_id: uuid.UUID, user: CurrentUser, session: Session
) -> None:
    application = await _get_own(session, user, application_id)
    await session.delete(application)
    await session.commit()
