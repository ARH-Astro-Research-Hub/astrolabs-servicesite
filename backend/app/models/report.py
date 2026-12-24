from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

ReportType = Literal["natal_overview"]
ReportText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1600)
]
EvidenceIds = Annotated[list[str], Field(min_length=1, max_length=5)]


class CreateReportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile_id: UUID
    report_type: ReportType


class DownloadReportRequest(CreateReportRequest):
    report_id: Annotated[str, StringConstraints(min_length=1, max_length=128)] | None = None


class NatalOverview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    chart_overview: ReportText
    planetary_themes: ReportText
    dasha_themes: ReportText
    ashtakavarga_themes: ReportText


class SectionEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    chart_overview: EvidenceIds
    planetary_themes: EvidenceIds
    dasha_themes: EvidenceIds
    ashtakavarga_themes: EvidenceIds


class GroundedNatalOverview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    report: NatalOverview
    section_evidence: SectionEvidence


class ReportEvidence(BaseModel):
    id: str
    label: str
    detail: str


class ReportResponse(GroundedNatalOverview):
    profile_id: UUID
    report_type: ReportType
    model: str
    report_id: str
    evidence: list[ReportEvidence]
