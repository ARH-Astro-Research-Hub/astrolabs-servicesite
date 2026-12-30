"""Build the static Saturn and Jupiter sign table from VedAstro (Lahiri).

Run from backend (about 8,000 calls; resumes from the cache file if interrupted):
    uv run --env-file .env python -m scripts.build_transit_table --cache /tmp/samples.json
"""

import argparse
import json
from datetime import date, timedelta
from pathlib import Path
from time import sleep

from app.astro_core.longitude import SIGNS
from app.services.birthchart.parsers import parse_longitudes
from app.services.transits import TABLE_PATH
from app.services.vedastro_client import (
    AstrologyUnavailable,
    Calculate,
    GeoLocation,
    Time,
    initialize_sdk,
    sdk_call,
)

FIRST, LAST = date(1950, 1, 1), date(2099, 12, 31)
PLANETS = ("Saturn", "Jupiter")
STEP = timedelta(days=7)
DAY = timedelta(days=1)
# A station can carry a planet over a boundary and back between two weekly samples.
NEAR_BOUNDARY_DEGREES = 0.25


def sign_of(longitude: float) -> str:
    return SIGNS[int(longitude // 30) % 12]


def _near_boundary(longitude: float) -> bool:
    offset = longitude % 30
    return min(offset, 30 - offset) < NEAR_BOUNDARY_DEGREES


def build_intervals(planet: str, sample, first: date = FIRST, last: date = LAST) -> list[dict]:
    """Sign intervals for one planet; `sample(day)` is its longitude at 00:00 UTC.

    A start date is the UTC date on which the planet entered the sign, and equals
    the previous interval's end.
    """
    changes = []  # (ingress date, sign)

    def search(low: date, high: date):
        """Record each ingress between two samples whose signs differ."""
        before, after = sign_of(sample(low)), sign_of(sample(high))
        if before == after:
            return
        if high - low == DAY:
            # The sign changed during `low`.
            changes.append((low, after))
            return
        middle = low + timedelta(days=(high - low).days // 2)
        search(low, middle)
        search(middle, high)

    day, end = first, last + DAY
    while day < end:
        following = min(day + STEP, end)
        here, there = sample(day), sample(following)
        if sign_of(here) != sign_of(there):
            search(day, following)
        elif _near_boundary(here) or _near_boundary(there):
            for offset in range((following - day).days):
                search(day + offset * DAY, day + (offset + 1) * DAY)
        day = following

    starts = [(first, sign_of(sample(first))), *changes]
    ends = [start for start, _ in starts[1:]] + [last]
    return [
        {"planet": planet, "sign": sign, "start": start.isoformat(), "end": finish.isoformat()}
        for (start, sign), finish in zip(starts, ends)
    ]


class Sampler:
    """Longitudes at 00:00 UTC, one VedAstro call per date for both planets."""

    def __init__(self, cache: Path):
        self.cache = cache
        self.values = json.loads(cache.read_text()) if cache.exists() else {}
        self.calls = 0
        # Geocentric sidereal longitudes do not depend on the place.
        self.place = GeoLocation("Greenwich", 0.0, 51.48)

    def __call__(self, day: date) -> dict:
        key = day.isoformat()
        if key not in self.values:
            self.values[key] = self._fetch(day)
            self.calls += 1
            if self.calls % 250 == 0:
                self.save()
                print(f"{self.calls} calls, at {key}", flush=True)
        return self.values[key]

    def _fetch(self, day: date) -> dict:
        moment = Time(f"00:00 {day:%d/%m/%Y} +00:00", self.place)
        for attempt in range(8):
            try:
                longitudes = parse_longitudes(sdk_call(Calculate.AllPlanetLongitude, moment))
                return {planet: longitudes[planet] for planet in PLANETS}
            except (AstrologyUnavailable, ValueError):
                if attempt == 7:
                    self.save()
                    raise
                sleep(min(120, 5 * 2**attempt))

    def save(self):
        self.cache.write_text(json.dumps(self.values))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, required=True)
    args = parser.parse_args()
    ayanamsa = initialize_sdk()
    sampler = Sampler(args.cache)
    intervals = []
    for planet in PLANETS:
        intervals += build_intervals(planet, lambda day: sampler(day)[planet])
        sampler.save()
    table = {
        "ayanamsa": ayanamsa,
        "source": "VedAstro",
        "range": [FIRST.isoformat(), LAST.isoformat()],
        "intervals": intervals,
    }
    TABLE_PATH.parent.mkdir(exist_ok=True)
    # One interval per line keeps the file reviewable.
    rows = ",\n".join("    " + json.dumps(item) for item in intervals)
    head = json.dumps({key: table[key] for key in ("ayanamsa", "source", "range")}, indent=2)
    TABLE_PATH.write_text(head[:-2] + ',\n  "intervals": [\n' + rows + "\n  ]\n}\n")
    print(f"done: {len(intervals)} intervals, {sampler.calls} calls", flush=True)


if __name__ == "__main__":
    main()
