"""Whole-sign and 27-nakshatra placements from existing sidereal longitudes."""

from bisect import bisect_right
from math import inf, isfinite, nextafter
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

POSITION_METHOD_VERSION = 1
Longitude = Annotated[float, Field(ge=0, lt=360)]
Degree = Annotated[float, Field(ge=0, lt=30)]
SignNumber = Annotated[int, Field(ge=1, le=12)]
Pada = Annotated[int, Field(ge=1, le=4)]

SIGNS = (
    "Aries",
    "Taurus",
    "Gemini",
    "Cancer",
    "Leo",
    "Virgo",
    "Libra",
    "Scorpio",
    "Sagittarius",
    "Capricorn",
    "Aquarius",
    "Pisces",
)
LORDS = (
    "Mars",
    "Venus",
    "Mercury",
    "Moon",
    "Sun",
    "Mercury",
    "Venus",
    "Mars",
    "Jupiter",
    "Saturn",
    "Saturn",
    "Jupiter",
)
NAKSHATRAS = (
    "Ashwini",
    "Bharani",
    "Krittika",
    "Rohini",
    "Mrigashira",
    "Ardra",
    "Punarvasu",
    "Pushya",
    "Ashlesha",
    "Magha",
    "Purva Phalguni",
    "Uttara Phalguni",
    "Hasta",
    "Chitra",
    "Swathi",
    "Vishakha",
    "Anuradha",
    "Jyeshtha",
    "Mula",
    "Purva Ashadha",
    "Uttara Ashadha",
    "Shravana",
    "Dhanishta",
    "Shatabhisha",
    "Purva Bhadrapada",
    "Uttara Bhadrapada",
    "Revati",
)

# Nakshatra lords follow the Vimshottari sequence, starting with Ashwini.
NAKSHATRA_LORDS = (
    "Ketu",
    "Venus",
    "Sun",
    "Moon",
    "Mars",
    "Rahu",
    "Jupiter",
    "Saturn",
    "Mercury",
)
# Compare against the nearest float for each exact rational boundary so a
# longitude just below an edge cannot move into the next pada by division.
PADA_STARTS = tuple(index * 10 / 3 for index in range(108))


class ZodiacPlacement(BaseModel):
    model_config = ConfigDict(frozen=True)

    longitude: Longitude
    rashi: str
    rashi_num: SignNumber
    rashi_lord: str
    degree_in_rashi: Degree
    nakshatra: str
    nakshatra_num: int = Field(ge=1, le=27)
    nakshatra_lord: str
    degree_in_nakshatra: float = Field(ge=0, lt=40 / 3)
    pada: Pada


def normalize_longitude(longitude: float) -> float:
    """Wrap finite degrees into [0, 360)."""
    if not isfinite(longitude):
        raise ValueError("Longitude must be finite")
    wrapped = longitude % 360
    # The modulo of a tiny negative float can round up to 360.
    return nextafter(360, -inf) if wrapped == 360 else wrapped


def zodiac_placement(sidereal_longitude: float) -> ZodiacPlacement:
    """Apply half-open sign, nakshatra and pada intervals starting at 0° Aries."""
    longitude = normalize_longitude(sidereal_longitude)
    sign = int(longitude // 30)
    nakshatra, pada = divmod(bisect_right(PADA_STARTS, longitude) - 1, 4)
    return ZodiacPlacement(
        longitude=longitude,
        rashi=SIGNS[sign],
        rashi_num=sign + 1,
        rashi_lord=LORDS[sign],
        degree_in_rashi=longitude - sign * 30,
        nakshatra=NAKSHATRAS[nakshatra],
        nakshatra_num=nakshatra + 1,
        nakshatra_lord=NAKSHATRA_LORDS[nakshatra % len(NAKSHATRA_LORDS)],
        degree_in_nakshatra=longitude - PADA_STARTS[nakshatra * 4],
        pada=pada + 1,
    )
