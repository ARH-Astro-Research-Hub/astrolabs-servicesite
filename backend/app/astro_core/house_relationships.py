"""Whole-sign house lords, lord placements, dispositors and sign exchange.

Houses count whole signs from the Lagna sign (house 1), matching the existing
D1 convention. Sign lords come from the existing seven-graha table in
`app.astro_core.longitude.LORDS`; Rahu/Ketu co-rulership is not used. Results
are sign-based facts with no yoga classification, strength or interpretation.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal, Optional

from app.astro_core.aspects import CLASSICAL_GRAHAS, count_signs, sign_at_count
from app.astro_core.longitude import LORDS
from app.astro_core.relationships import sign_number

HOUSE_RELATIONSHIP_METHOD_VERSION = 1
HOUSE_CONVENTION = "whole_sign_from_lagna"


@dataclass(frozen=True)
class HouseLord:
    house: int
    sign: int
    lord: str


@dataclass(frozen=True)
class HouseLordPlacement:
    house: int
    sign: int
    lord: str
    # None when the lord's longitude was not supplied.
    lord_sign: Optional[int]
    lord_house: Optional[int]


@dataclass(frozen=True)
class Dispositor:
    body: str
    sign: int
    dispositor: str


@dataclass(frozen=True)
class DispositorChain:
    # Starts with the requested body; each next name rules the previous one's sign.
    path: tuple[str, ...]
    # own_sign: the last body rules its own sign. cycle: the last body's
    # dispositor already appears in the path. unavailable: its longitude is missing.
    end: Literal["own_sign", "cycle", "unavailable"]


@dataclass(frozen=True)
class SignExchange:
    first: str
    first_sign: int
    second: str
    second_sign: int


def sign_lord(sign: int) -> str:
    count_signs(1, sign)  # validates the sign number
    return LORDS[sign - 1]


def house_of_sign(lagna_sign: int, sign: int) -> int:
    """1-based whole-sign house of `sign` when Lagna is in `lagna_sign`."""
    return count_signs(lagna_sign, sign)


def house_lords(lagna_longitude: float) -> tuple[HouseLord, ...]:
    """Sign and lord of houses 1–12 from the Lagna longitude."""
    lagna_sign = sign_number(lagna_longitude)
    return tuple(
        HouseLord(house, sign, sign_lord(sign))
        for house in range(1, 13)
        for sign in (sign_at_count(lagna_sign, house),)
    )


def houses_owned(graha: str, lagna_longitude: float) -> tuple[int, ...]:
    """Houses whose sign the graha rules; empty for bodies outside the lord table."""
    return tuple(item.house for item in house_lords(lagna_longitude) if item.lord == graha)


def house_lord_placements(
    lagna_longitude: float, longitudes: Mapping[str, float]
) -> tuple[HouseLordPlacement, ...]:
    """Where each house lord sits, by sign and whole-sign house."""
    lagna_sign = sign_number(lagna_longitude)
    placements = []
    for item in house_lords(lagna_longitude):
        if item.lord in longitudes:
            lord_sign = sign_number(longitudes[item.lord])
            lord_house: Optional[int] = house_of_sign(lagna_sign, lord_sign)
        else:
            lord_sign = lord_house = None
        placements.append(
            HouseLordPlacement(item.house, item.sign, item.lord, lord_sign, lord_house)
        )
    return tuple(placements)


def dispositors(longitudes: Mapping[str, float]) -> tuple[Dispositor, ...]:
    """Lord of the sign each supplied body occupies, following mapping order."""
    result = []
    for body, longitude in longitudes.items():
        sign = sign_number(longitude)
        result.append(Dispositor(body, sign, sign_lord(sign)))
    return tuple(result)


def dispositor_chain(body: str, longitudes: Mapping[str, float]) -> DispositorChain:
    """Follow sign lords from `body` until own sign, a repeat or a missing longitude."""
    path = [body]
    while True:
        current = path[-1]
        if current not in longitudes:
            return DispositorChain(tuple(path), "unavailable")
        lord = sign_lord(sign_number(longitudes[current]))
        if lord == current:
            return DispositorChain(tuple(path), "own_sign")
        if lord in path:
            return DispositorChain(tuple(path), "cycle")
        path.append(lord)


def sign_exchanges(longitudes: Mapping[str, float]) -> tuple[SignExchange, ...]:
    """Pairs of classical grahas each occupying a sign the other rules.

    Each pair appears once, ordered by the first graha's position in the
    mapping. No Maha/Khala/Dainya classification is applied.
    """
    present = [
        (name, sign_number(value))
        for name, value in longitudes.items()
        if name in CLASSICAL_GRAHAS
    ]
    return tuple(
        SignExchange(first, first_sign, second, second_sign)
        for index, (first, first_sign) in enumerate(present)
        for second, second_sign in present[index + 1 :]
        if first != second
        and sign_lord(first_sign) == second
        and sign_lord(second_sign) == first
    )
