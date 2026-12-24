"""Angular separation and same-sign association from sidereal longitudes.

Pure functions on numeric degrees: no provider calls, chart models or orbs.
Same-sign association and angular distance are separate facts. Bodies 1° apart
can be in different signs, and bodies almost 30° apart can share one.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from itertools import combinations
from math import inf, isfinite, nextafter

RELATIONSHIP_METHOD_VERSION = 1


@dataclass(frozen=True)
class BodyPair:
    first: str
    second: str
    separation_degrees: float
    same_sign: bool


def _normalize(longitude: float) -> float:
    if not isfinite(longitude):
        raise ValueError("Longitude must be finite")
    wrapped = longitude % 360
    # The modulo of a tiny negative float can round up to 360.
    return nextafter(360, -inf) if wrapped == 360 else wrapped


def _sign_number(longitude: float) -> int:
    return int(_normalize(longitude) // 30) + 1


def angular_separation(first: float, second: float) -> float:
    """Return the shortest arc between two longitudes, in degrees [0, 180]."""
    delta = abs(_normalize(first) - _normalize(second))
    return min(delta, 360 - delta)


def is_same_sign(first: float, second: float) -> bool:
    """Whether both longitudes fall in one half-open 30° sign."""
    return _sign_number(first) == _sign_number(second)


def pairwise_relationships(longitudes: Mapping[str, float]) -> tuple[BodyPair, ...]:
    """Describe every unordered pair once, following the mapping's order."""
    return tuple(
        BodyPair(
            first=first,
            second=second,
            separation_degrees=angular_separation(first_longitude, second_longitude),
            same_sign=is_same_sign(first_longitude, second_longitude),
        )
        for (first, first_longitude), (second, second_longitude) in combinations(
            longitudes.items(), 2
        )
    )


def same_sign_groups(longitudes: Mapping[str, float]) -> dict[int, tuple[str, ...]]:
    """Map 1-based sign numbers (Aries = 1) to the two or more bodies in each."""
    signs: dict[int, list[str]] = {}
    for name, longitude in longitudes.items():
        signs.setdefault(_sign_number(longitude), []).append(name)
    return {
        sign: tuple(names) for sign, names in sorted(signs.items()) if len(names) > 1
    }
