from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.models.person_centric_findings import PersonCentricFindings

ReportType = Literal["natal_overview"]
Rating = Literal["spot_on", "partially", "missed"]


class CreateReportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile_id: UUID
    report_type: ReportType


class DownloadReportRequest(CreateReportRequest):
    report_id: Annotated[str, StringConstraints(min_length=1, max_length=128)] | None = None


class FeedbackRequest(CreateReportRequest):
    report_id: UUID
    checkpoint: Annotated[int, Field(ge=0, le=2)]
    rating: Rating


class ReportResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile_id: UUID
    report_type: ReportType
    model: str
    report_id: str
    created_at: datetime
    report: PersonCentricFindings
    # The reader's rating of each past checkpoint, keyed by its position.
    feedback: dict[int, Rating] = Field(default_factory=dict)
