import uuid
from datetime import datetime

from sqlalchemy import BigInteger, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, created_at, uuid_pk


class User(Base):
    __tablename__ = "users"
    # Only one shared guest user can exist.
    __table_args__ = (
        Index(
            "uq_users_single_guest",
            "is_guest",
            unique=True,
            postgresql_where=text("is_guest"),
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    github_id: Mapped[int | None] = mapped_column(BigInteger, unique=True)
    email: Mapped[str | None] = mapped_column(String(320))
    name: Mapped[str | None] = mapped_column(String(255))
    avatar_url: Mapped[str | None] = mapped_column(String(2048))
    is_guest: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    created_at: Mapped[datetime] = created_at()
