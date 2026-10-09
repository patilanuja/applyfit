import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import Enum, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, created_at, uuid_pk


class AnalysisStatus(StrEnum):
    queued = "queued"
    running = "running"
    done = "done"
    failed = "failed"


class FitAnalysis(Base):
    __tablename__ = "fit_analyses"

    id: Mapped[uuid.UUID] = uuid_pk()
    application_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), index=True
    )
    resume_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("resumes.id", ondelete="CASCADE")
    )
    # Hash of the resume id and job description, so a repeat can reuse a result.
    input_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    status: Mapped[AnalysisStatus] = mapped_column(
        Enum(AnalysisStatus, name="analysis_status"), default=AnalysisStatus.queued
    )
    score: Mapped[int | None]
    matched_skills: Mapped[list[Any] | None] = mapped_column(JSONB)
    missing_skills: Mapped[list[Any] | None] = mapped_column(JSONB)
    suggested_bullets: Mapped[list[Any] | None] = mapped_column(JSONB)
    model: Mapped[str | None] = mapped_column(String(255))
    latency_ms: Mapped[int | None]
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = created_at()
