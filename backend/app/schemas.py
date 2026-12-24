from datetime import date, datetime, timezone

from pydantic import BaseModel, ConfigDict, Field


class BirthChartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    birth_date: date = Field(le=date(9879, 12, 31))
    birth_time: str = Field(
        pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$", examples=["14:30"]
    )
    timezone_offset: str = Field(
        pattern=r"^[+-](?:(?:0[0-9]|1[0-3]):[0-5][0-9]|14:00)$",
        examples=["+05:30"],
        description="UTC offset at birth, including any daylight-saving adjustment.",
    )
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    location_name: str = Field(default="Birth location", min_length=1, max_length=200)

    def utc_instant(self) -> datetime:
        moment = datetime.fromisoformat(
            f"{self.birth_date}T{self.birth_time}:00{self.timezone_offset}"
        )
        return moment.astimezone(timezone.utc)
