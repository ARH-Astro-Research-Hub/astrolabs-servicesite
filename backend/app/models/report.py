from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints

ReportType = Literal["natal_overview"]
ReportText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class CreateReportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile_id: UUID
    report_type: ReportType


class NatalOverview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    chart_overview: ReportText
    planetary_themes: ReportText
    dasha_themes: ReportText
    ashtakavarga_themes: ReportText


class ReportResponse(BaseModel):
    profile_id: UUID
    report_type: ReportType
    model: str
    report: NatalOverview
