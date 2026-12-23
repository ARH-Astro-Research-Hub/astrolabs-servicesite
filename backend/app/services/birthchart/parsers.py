import re

from app.models.chart import (
    AshtakavargaData,
    DashaPeriod,
    HouseData,
    LagnaData,
    PlanetPosition,
)

SIGNS = [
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
]
LORDS = [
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
]
NAKSHATRAS = [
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
]


def lagna_from_longitude(longitude):
    lon = float(longitude)
    if not 0 <= lon < 360:
        raise ValueError("Invalid sidereal longitude")
    sign = int(lon // 30)
    segment = lon / (360 / 27)
    return LagnaData(
        rashi=SIGNS[sign],
        rashi_num=sign + 1,
        longitude=lon,
        degree_in_rashi=lon % 30,
        nakshatra=NAKSHATRAS[int(segment)],
        pada=int((segment % 1) * 4) + 1,
    )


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
    base = lagna_from_longitude(lon).model_dump()
    base.update(
        rashi=sign["Name"],
        rashi_num=SIGNS.index(sign["Name"]) + 1,
        degree_in_rashi=float(sign["DegreesIn"]["TotalDegrees"]),
        nakshatra=constellation[1],
        pada=int(constellation[2]),
    )
    return PlanetPosition(
        **base,
        name=name,
        house=int(data["HousePlanetOccupiesBasedOnSign"].removeprefix("House")),
        is_retrograde=data["IsPlanetRetrograde"] in ("True", True),
    )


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


def parse_ashtakavarga(bav, sav):
    return AshtakavargaData(
        bav={name: row["Rows"] for name, row in bav.items()},
        sav=sav["Sarvashtakavarga"]["Rows"],
    )
