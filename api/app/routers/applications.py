import uuid
from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser
from app.db import get_session
from app.models import Application, User
from app.schemas.application import (
    ApplicationCreate,
    ApplicationOut,
    ApplicationUpdate,
)

router = APIRouter(prefix="/applications", tags=["applications"])

Session = Annotated[AsyncSession, Depends(get_session)]


async def _get_own(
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


@router.get("", response_model=list[ApplicationOut])
async def list_applications(
    user: CurrentUser, session: Session
) -> Sequence[Application]:
    """The user's applications, newest first."""
    result = await session.scalars(
        select(Application)
        .where(Application.user_id == user.id)
        .order_by(Application.created_at.desc(), Application.id)
    )
    return result.all()


@router.post("", response_model=ApplicationOut, status_code=status.HTTP_201_CREATED)
async def create_application(
    body: ApplicationCreate, user: CurrentUser, session: Session
) -> Application:
    application = Application(user_id=user.id, **body.model_dump())
    session.add(application)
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
    """Change only the fields sent."""
    application = await _get_own(session, user, application_id)
    for field, value in body.model_dump(exclude_unset=True).items():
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
