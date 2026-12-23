"""Manual network inspection; saves synthetic sample responses for parser tests."""

import json
from pathlib import Path

from vedastro import HouseName

from app.services.vedastro_client import (
    Calculate,
    GeoLocation,
    PlanetName,
    Time,
    initialize_sdk,
)

initialize_sdk()
t = Time("14:30 25/10/1992 +05:30", GeoLocation("Mumbai", 72.8777, 19.076))
calls = {
    "outer_ephemeris": lambda: Calculate.call(
        "EphemerisPositions",
        {
            "time": "1992-10-25T14:30:00+05:30",
            "objects": ["Uranus", "Neptune", "Pluto"],
            "frame": "Ecliptic",
            "coordinates": "Spherical",
        },
    ),
    "ayanamsa": lambda: Calculate.AyanamsaDegree(t),
    "house_longitudes": lambda: Calculate.AllHouseLongitudes(t),
    "planets": lambda: Calculate.AllPlanetData(PlanetName.Sun, t),
    "houses": lambda: Calculate.AllHouseData(HouseName.House1, t),
    "dasha": lambda: Calculate.DasaForLife(t, "VimshottariJanma", depth=3),
    "bav": lambda: Calculate.BhinnashtakavargaChart(t),
    "sav": lambda: Calculate.SarvashtakavargaChart(t),
}
for name, call in calls.items():
    path = Path("tests/fixtures") / f"{name}.json"
    if path.exists():
        continue
    try:
        result = call()
        path.write_text(json.dumps(result, indent=2))
        print(name, str(result)[:1500], flush=True)
    except (AttributeError, RuntimeError, ValueError, OSError) as exc:
        print(name, type(exc).__name__, str(exc)[:300], flush=True)
