import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models import AnalysisStatus
from app.services.fit import MatchedSkill


class AnalysisCreated(BaseModel):
    """A new analysis: queued, or done straight away from a cached result."""

    analysis_id: uuid.UUID
    status: AnalysisStatus


class FitAnalysisOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    application_id: uuid.UUID
    # The application's, so a page showing the analysis needn't fetch it too.
    company: str
    role: str
    resume_id: uuid.UUID
    status: AnalysisStatus
    # Set once the analysis is done.
    score: int | None
    matched_skills: list[MatchedSkill] | None
    missing_skills: list[str] | None
    suggested_bullets: list[str] | None
    model: str | None
    latency_ms: int | None
    # Why it failed, in words fit for the user.
    error: str | None
    created_at: datetime
