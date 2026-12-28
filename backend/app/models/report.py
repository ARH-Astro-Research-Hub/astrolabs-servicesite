from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.models.person_centric_findings import PersonCentricFindings

ReportType = Literal["natal_overview"]


class CreateReportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile_id: UUID
    report_type: ReportType


class DownloadReportRequest(CreateReportRequest):
    report_id: Annotated[str, StringConstraints(min_length=1, max_length=128)] | None = None


class ReportResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile_id: UUID
    report_type: ReportType
    model: str
    report_id: str
    created_at: datetime
    report: PersonCentricFindings
