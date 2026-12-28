from datetime import datetime
from math import isclose
from typing import Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    Field,
    FiniteFloat,
    computed_field,
    model_validator,
)

from app.astro_core import CALCULATION_CACHE_VERSION
from app.astro_core.longitude import (
    POSITION_METHOD_VERSION,
    Degree,
    Longitude,
    Pada,
    SignNumber,
    ZodiacPlacement,
    zodiac_placement,
)
from app.models.planets import CHART_BODIES


class LagnaData(BaseModel):
    rashi: str
    rashi_num: SignNumber
    longitude: Longitude
    degree_in_rashi: Degree
    nakshatra: str
    pada: Pada

    @computed_field
    @property
    def position(self) -> ZodiacPlacement:
        return zodiac_placement(self.longitude)

    @computed_field
    @property
    def legacy_placement_matches_longitude(self) -> bool:
        position = self.position
        return (
            self.rashi == position.rashi
            and self.rashi_num == position.rashi_num
            and self.nakshatra == position.nakshatra
            and self.pada == position.pada
            # VedAstro can serialize absolute and in-sign degrees one arcsecond apart.
            and isclose(
                self.degree_in_rashi,
                position.degree_in_rashi,
                rel_tol=0,
                abs_tol=1 / 3600 + 1e-12,
            )
        )


class PlanetPosition(LagnaData):
    name: str
    house: SignNumber
    is_retrograde: bool
    longitude_speed_deg_per_day: FiniteFloat | None = None
    equatorial_declination_deg: float | None = Field(
        default=None,
        ge=-90,
        le=90,
        description="Declination in degrees; only on charts cached before version 3.",
    )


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


class CalculationMetadata(BaseModel):
    provider: Literal["VedAstro"] = "VedAstro"
    zodiac: Literal["sidereal"] = "sidereal"
    longitude_unit: Literal["degrees"] = "degrees"
    ayanamsa: str | None
    house_system: Literal["whole_sign"] = "whole_sign"
    node_convention: Literal["mean", "true"] | None = None
    birth_instant_utc: AwareDatetime
    birth_time_basis: Literal["utc_offset"] = "utc_offset"
    cache_version: int = CALCULATION_CACHE_VERSION
    position_method: Literal["longitude_half_open"] = "longitude_half_open"
    position_method_version: int = POSITION_METHOD_VERSION
    # The AllPlanetData values describe charts cached before version 3.
    traditional_longitude_source: Literal[
        "AllPlanetLongitude", "AllPlanetData.PlanetNirayanaLongitude"
    ] = "AllPlanetLongitude"
    traditional_speed_source: Literal[
        "EphemerisPositions.longitudeDegreesPerDay (tropical)",
        "AllPlanetData.PlanetSpeed",
    ] = "EphemerisPositions.longitudeDegreesPerDay (tropical)"
    lagna_longitude_source: Literal["AllHouseLongitudes.House1.Mid"] = (
        "AllHouseLongitudes.House1.Mid"
    )
    outer_longitude_source: Literal["EphemerisPositions minus AyanamsaDegree"] = (
        "EphemerisPositions minus AyanamsaDegree"
    )
    outer_speed_source: Literal["EphemerisPositions.longitudeDegreesPerDay (tropical)"] = (
        "EphemerisPositions.longitudeDegreesPerDay (tropical)"
    )


class ChartData(AshtakavargaData):
    calculation_metadata: CalculationMetadata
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
