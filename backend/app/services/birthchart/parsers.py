import re

from app.astro_core.longitude import LORDS, SIGNS, zodiac_placement
from app.models.planets import TRADITIONAL_GRAHAS
from app.models.chart import (
    AshtakavargaData,
    DashaPeriod,
    HouseData,
    LagnaData,
    PlanetPosition,
)


def lagna_from_longitude(longitude):
    lon = float(longitude)
    if not 0 <= lon < 360:
        raise ValueError("Invalid sidereal longitude")
    position = zodiac_placement(lon)
    return LagnaData(
        longitude=position.longitude,
        rashi=position.rashi,
        rashi_num=position.rashi_num,
        degree_in_rashi=position.degree_in_rashi,
        nakshatra=position.nakshatra,
        pada=position.pada,
    )


def _parse_declination(data):
    value = data.get("PlanetDeclination")
    if isinstance(value, (str, int, float)) and not isinstance(value, bool):
        try:
            degrees = float(value)
        except (ValueError, OverflowError):
            return None
        if -90 <= degrees <= 90:
            return degrees
    return None


def parse_planet(name, data):
    lon = float(data["PlanetNirayanaLongitude"]["TotalDegrees"])
    sign = data["PlanetRasiD1Sign"]
    constellation = re.fullmatch(r"(.+) - ([1-4])", data["PlanetConstellation"])
    if not constellation or data["IsPlanetRetrograde"] not in (
        "True",
        "False",
        True,
        False,
    ):
        raise ValueError("Invalid planet data")
    if not 0 <= lon < 360:
        raise ValueError("Invalid sidereal longitude")
    return PlanetPosition(
        longitude=lon,
        rashi=sign["Name"],
        rashi_num=SIGNS.index(sign["Name"]) + 1,
        degree_in_rashi=float(sign["DegreesIn"]["TotalDegrees"]),
        nakshatra=constellation[1],
        pada=int(constellation[2]),
        name=name,
        house=int(data["HousePlanetOccupiesBasedOnSign"].removeprefix("House")),
        is_retrograde=data["IsPlanetRetrograde"] in ("True", True),
        longitude_speed_deg_per_day=data.get("PlanetSpeed"),
        equatorial_declination_deg=_parse_declination(data),
    )


def parse_longitudes(data):
    """Read "Sun - 188.4, Moon - 181.9, ..." sidereal longitudes."""
    if not isinstance(data, str):
        raise ValueError("Invalid planet longitudes")
    pairs = [item.split(" - ") for item in data.split(",")]
    longitudes = {name.strip(): float(value) for name, value in pairs}
    if len(pairs) != len(longitudes) or set(longitudes) != set(TRADITIONAL_GRAHAS):
        raise ValueError("Expected each traditional graha once")
    if not all(0 <= value < 360 for value in longitudes.values()):
        raise ValueError("Invalid sidereal longitude")
    return longitudes


def parse_houses(rows, planets):
    by_number = {int(r["House"].removeprefix("House")): float(r["Mid"]) for r in rows}
    if set(by_number) != set(range(1, 13)):
        raise ValueError("Missing house cusps")
    lagna = lagna_from_longitude(by_number[1])
    houses = {}
    for number, cusp in by_number.items():
        # D1 houses count whole signs from Lagna; cusps retain VedAstro bhava middles.
        sign = (lagna.rashi_num + number - 2) % 12
        houses[number] = HouseData(
            house_num=number,
            rashi=SIGNS[sign],
            rashi_num=sign + 1,
            lord=LORDS[sign],
            cusp_longitude=cusp,
            planets=[p.name for p in planets.values() if p.house == number],
        )
    return lagna, houses


def parse_dasha(data):
    if (
        data["System"] != "VimshottariJanma"
        or data["LifeSpanYears"] != 120
        or not data["IsApplicable"]
    ):
        raise ValueError("Unexpected dasha system")
    records = data["Periods"]
    nodes = {
        r["Id"]: DashaPeriod(planet=r["Lord"]["Name"], start=r["Start"], end=r["End"])
        for r in records
    }
    if len(nodes) != len(records) or not nodes:
        raise ValueError("Invalid period ids")
    roots = []
    for r in records:
        if r["Level"] not in (1, 2, 3):
            raise ValueError("Unexpected dasha depth")
        node = nodes[r["Id"]]
        if r["ParentId"] is None:
            if r["Level"] != 1:
                raise ValueError("Invalid root level")
            roots.append(node)
        else:
            parent = next(p for p in records if p["Id"] == r["ParentId"])
            if parent["Level"] != r["Level"] - 1:
                raise ValueError("Invalid parent level")
            nodes[r["ParentId"]].sub_periods.append(node)
    return [DashaPeriod.model_validate(r.model_dump()) for r in roots]


def parse_ashtakavarga(bav):
    rows = {name: row["Rows"] for name, row in bav.items()}
    # Sarvashtakavarga is the per-sign sum of the seven Bhinnashtakavarga rows.
    return AshtakavargaData(bav=rows, sav=[sum(sign) for sign in zip(*rows.values())])
