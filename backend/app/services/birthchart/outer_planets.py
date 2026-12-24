"""Outer-body positions via the SDK's generic ephemeris endpoint."""

import math

from app.astro_core.longitude import normalize_longitude
from app.models.chart import PlanetPosition
from app.models.planets import OUTER_PLANETS
from app.services.birthchart.parsers import lagna_from_longitude
from app.services.vedastro_client import (
    AstrologyUnavailable,
    Calculate,
    birth_moment,
    sdk_call,
)


def parse_outer_planets(ephemeris, ayanamsa, lagna_rashi_num):
    # Explicitly reject changed conventions instead of silently mixing zodiacs.
    expected = {
        "frame": "Ecliptic",
        "coordinates": "Spherical",
        "center": "Geocentric",
        "epoch": "OfDate",
        "zodiac": "Tropical",
        "geometric": False,
    }
    if any(ephemeris.get(key) != value for key, value in expected.items()):
        raise ValueError("Unexpected ephemeris coordinate conventions")
    offset = float(ayanamsa["TotalDegrees"])
    if not math.isfinite(offset):
        raise ValueError("Invalid ayanamsa")
    planets = {}
    for row in ephemeris["positions"]:
        name = row["object"]
        if name not in OUTER_PLANETS:
            continue
        if name in planets:
            raise ValueError("Duplicate outer planet")
        longitude = float(row["longitudeDegrees"])
        speed = float(row["longitudeDegreesPerDay"])
        if not 0 <= longitude < 360 or not math.isfinite(speed):
            raise ValueError("Invalid outer planet coordinates or speed")
        position = lagna_from_longitude(normalize_longitude(longitude - offset))
        planets[name] = PlanetPosition(
            **position.model_dump(exclude_computed_fields=True),
            name=name,
            house=(position.rashi_num - lagna_rashi_num) % 12 + 1,
            is_retrograde=speed < 0,
            longitude_speed_deg_per_day=speed,
        )
    if set(planets) != set(OUTER_PLANETS):
        raise ValueError("Missing outer planets")
    return planets


def calculate_outer_planets(birth, lagna_rashi_num):
    # The endpoint returns tropical coordinates; root-configured SDK ayanamsa
    # supplies the matching sidereal offset. Speeds describe tropical motion.
    ephemeris = sdk_call(
        Calculate.call,
        "EphemerisPositions",
        {
            "time": f"{birth.birth_date}T{birth.birth_time}:00{birth.timezone_offset}",
            "objects": list(OUTER_PLANETS),
            "frame": "Ecliptic",
            "coordinates": "Spherical",
        },
    )
    ayanamsa = sdk_call(Calculate.AyanamsaDegree, birth_moment(birth))
    try:
        return parse_outer_planets(ephemeris, ayanamsa, lagna_rashi_num)
    except (KeyError, TypeError, ValueError) as exc:
        raise AstrologyUnavailable from exc
