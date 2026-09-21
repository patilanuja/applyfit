import uuid
from datetime import date, datetime
from typing import Annotated, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from app.models import ApplicationStatus


def _no_nul(value: str) -> str:
    # Postgres text can't hold NUL characters; reject them here instead of a 500.
    if "\x00" in value:
        raise ValueError("must not contain NUL characters")
    return value


NoNul = AfterValidator(_no_nul)

Name = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=255),
    NoNul,
]
# http or https in any case, followed by a host.
JobUrl = Annotated[
    str, Field(max_length=2048, pattern=r"^(?i:https?)://[^\s/]+"), NoNul
]
# Long enough for a real posting; keeps the LLM prompt within budget later.
JobDescription = Annotated[str, Field(max_length=12_000), NoNul]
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

    @model_validator(mode="after")
    def required_fields_not_null(self) -> Self:
        for field in ("company", "role", "status"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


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


class ApplicationPage(BaseModel):
    items: list[ApplicationOut]
    total: int
    limit: int
    offset: int
