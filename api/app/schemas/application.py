import uuid
from datetime import date, datetime
from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
)

from app.models import ApplicationStatus


def _no_nul(value: str) -> str:
    # Postgres text can't hold NUL characters; reject them here instead of a 500.
    if "\x00" in value:
        raise ValueError("must not contain NUL characters")
    return value


NoNul = AfterValidator(_no_nul)

MAX_NAME = 255
# Long enough for a real posting; keeps the LLM prompt within budget later.
MAX_JOB_DESCRIPTION = 12_000

Name = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_NAME),
    NoNul,
]
# http or https in any case, followed by a host.
JobUrl = Annotated[
    str, Field(max_length=2048, pattern=r"^(?i:https?)://[^\s/]+"), NoNul
]
JobDescription = Annotated[str, Field(max_length=MAX_JOB_DESCRIPTION), NoNul]
Notes = Annotated[str, Field(max_length=10_000), NoNul]


class ApplicationCreate(BaseModel):
    company: Name
    role: Name
    job_url: JobUrl | None = None
    job_description: JobDescription | None = None
    status: ApplicationStatus = ApplicationStatus.saved
    follow_up_on: date | None = None
    notes: Notes | None = None


class ApplicationUpdate(BaseModel):
    """Every field is optional; only the fields sent are changed."""

    company: Name | None = None
    role: Name | None = None
    job_url: JobUrl | None = None
    job_description: JobDescription | None = None
    status: ApplicationStatus | None = None
    follow_up_on: date | None = None
    notes: Notes | None = None

    # Runs only for fields that were sent, so the error names the field.
    @field_validator("company", "role", "status")
    @classmethod
    def required_fields_not_null[T](cls, value: T | None) -> T:
        if value is None:
            raise ValueError("cannot be null")
        return value


class StatusChange(BaseModel):
    status: ApplicationStatus


class JobImportRequest(BaseModel):
    url: JobUrl


class ImportedJob(BaseModel):
    """What a job posting's page says; null where the page didn't say."""

    company: str | None
    role: str | None
    job_description: str | None


class ApplicationFit(BaseModel):
    """A finished analysis of the current job description and active resume."""

    analysis_id: uuid.UUID
    score: int


class ApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company: str
    role: str
    job_url: str | None
    job_description: str | None
    status: ApplicationStatus
    follow_up_on: date | None
    notes: str | None
    created_at: datetime
    updated_at: datetime
    # The latest one; null until analyzed, and again once the inputs change.
    fit: ApplicationFit | None = None


class ApplicationPage(BaseModel):
    items: list[ApplicationOut]
    total: int
    limit: int
    offset: int
