from datetime import date, datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.models.chart import ChartResponse
from app.schemas import BirthChartRequest


class CreateProfileRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
    ]
    birth: BirthChartRequest


class ProfileSummary(BaseModel):
    profile_id: UUID
    label: str
    created_at: datetime
    birth_date: date | None = None
    birth_time: str | None = None
    birth_place: str | None = None


class ProfileDetail(ProfileSummary):
    chart: ChartResponse
