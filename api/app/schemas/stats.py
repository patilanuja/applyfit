from datetime import date

from pydantic import BaseModel, Field


class WeekCount(BaseModel):
    # The Monday the week starts on, in UTC.
    week_start: date
    count: int


class Stats(BaseModel):
    weekly: list[WeekCount] = Field(
        description="Applications added per week: the last 8 weeks, oldest first"
    )
    applied: int = Field(description="Applications that got past Saved")
    responded: int = Field(
        description="Applied applications that reached Interview, Offer or Rejected"
    )
    response_rate: float | None = Field(
        description="responded / applied, from 0 to 1; null before any applied"
    )
    analyzed: int = Field(description="Applications with a finished fit analysis")
    average_fit_score: float | None = Field(
        description="Mean of each analyzed application's latest score"
    )
