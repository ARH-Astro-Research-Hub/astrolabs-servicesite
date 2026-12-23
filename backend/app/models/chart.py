from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, model_validator

from app.models.planets import CHART_BODIES

Longitude = Annotated[float, Field(ge=0, lt=360)]
Degree = Annotated[float, Field(ge=0, lt=30)]
SignNumber = Annotated[int, Field(ge=1, le=12)]


class LagnaData(BaseModel):
    rashi: str
    rashi_num: SignNumber
    longitude: Longitude
    degree_in_rashi: Degree
    nakshatra: str
    pada: int = Field(ge=1, le=4)


class PlanetPosition(LagnaData):
    name: str
    house: SignNumber
    is_retrograde: bool


class HouseData(BaseModel):
    house_num: SignNumber
    rashi: str
    rashi_num: SignNumber
    lord: str
    cusp_longitude: Longitude
    planets: list[str]


class DashaPeriod(BaseModel):
    planet: str
    start: datetime
    end: datetime
    sub_periods: list["DashaPeriod"] = Field(default_factory=list)

    @model_validator(mode="after")
    def valid_period(self):
        if (
            self.start.tzinfo is None
            or self.end.tzinfo is None
            or self.end <= self.start
        ):
            raise ValueError("Dasha periods require ordered timezone-aware dates")
        for child in self.sub_periods:
            if child.start < self.start or child.end > self.end:
                raise ValueError("Subperiod outside parent")
        return self


class AshtakavargaData(BaseModel):
    bav: dict[str, list[int]]
    sav: list[int]

    @model_validator(mode="after")
    def valid_bindus(self):
        expected = {"Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"}
        if set(self.bav) != expected:
            raise ValueError("BAV must contain seven planets")
        for row in self.bav.values():
            if len(row) != 12 or any(
                type(n) is not int or not 0 <= n <= 8 for n in row
            ):
                raise ValueError("Invalid BAV bindus")
        if (
            len(self.sav) != 12
            or any(type(n) is not int or n < 0 for n in self.sav)
            or sum(self.sav) != 337
        ):
            raise ValueError("Invalid SAV bindus")
        if self.sav != [
            sum(row[index] for row in self.bav.values()) for index in range(12)
        ]:
            raise ValueError("SAV must equal summed BAV bindus per sign")
        return self


class ChartData(AshtakavargaData):
    lagna: LagnaData
    planets: dict[str, PlanetPosition]
    houses: dict[int, HouseData]
    dasha_tree: list[DashaPeriod]

    @model_validator(mode="after")
    def complete_chart(self):
        expected = set(CHART_BODIES)
        if (
            set(self.planets) != expected
            or set(self.houses) != set(range(1, 13))
            or not self.dasha_tree
        ):
            raise ValueError(
                "Chart requires twelve bodies, twelve houses, and dasha periods"
            )
        for name, planet in self.planets.items():
            if name != planet.name or name not in self.houses[planet.house].planets:
                raise ValueError("Inconsistent planet placement")
        return self


class ChartResponse(BaseModel):
    input_hash: str
    ayanamsa: str
    data: ChartData


class AshtakavargaResponse(BaseModel):
    input_hash: str
    ayanamsa: str
    data: AshtakavargaData


class PlanetAshtakavargaResponse(BaseModel):
    input_hash: str
    ayanamsa: str
    planet: str
    bav: list[int]
