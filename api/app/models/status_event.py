import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.application import ApplicationStatus, application_status
from app.models.base import Base, uuid_pk


class StatusEvent(Base):
    __tablename__ = "status_events"

    id: Mapped[uuid.UUID] = uuid_pk()
    application_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), index=True
    )
    # None when the application is first created.
    from_status: Mapped[ApplicationStatus | None] = mapped_column(application_status)
    to_status: Mapped[ApplicationStatus] = mapped_column(application_status)
    # The insert's own time, not the transaction's: a change that waited for
    # another's row lock must come after it.
    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp()
    )
