"""Parashari full sign aspects (graha drishti) of the seven classical grahas.

Every classical graha fully aspects the 7th sign from its own; Mars also the
4th and 8th, Jupiter the 5th and 9th, Saturn the 3rd and 10th. Counting is
inclusive: the occupied sign is the 1st. Aspects are sign-to-sign facts, so no
orb, degree strength or partial aspect is applied.

Rahu, Ketu and the outer bodies neither cast nor receive aspects here; their
conventions await owner approval. Other names in an input mapping are ignored.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from app.astro_core.relationships import sign_number

ASPECT_METHOD_VERSION = 1
ASPECT_CONVENTION = "parashari_full_graha_drishti_inclusive_sign_count"

CLASSICAL_GRAHAS = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")
FULL_ASPECT_COUNTS: dict[str, tuple[int, ...]] = {
    "Sun": (7,),
    "Moon": (7,),
    "Mars": (4, 7, 8),
    "Mercury": (7,),
    "Jupiter": (5, 7, 9),
    "Venus": (7,),
    "Saturn": (3, 7, 10),
}


@dataclass(frozen=True)
class SignAspect:
    graha: str
    from_sign: int
    count: int
    target_sign: int


@dataclass(frozen=True)
class GrahaAspect:
    aspecting: str
    aspected: str
    count: int
    from_sign: int
    target_sign: int


def count_signs(from_sign: int, to_sign: int) -> int:
    """Inclusive count from one 1-based sign to another: same sign = 1, opposite = 7."""
    _check_sign(from_sign)
    _check_sign(to_sign)
    return (to_sign - from_sign) % 12 + 1


def sign_at_count(from_sign: int, count: int) -> int:
    """The 1-based sign reached by counting `count` signs inclusively from `from_sign`."""
    _check_sign(from_sign)
    if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= 12:
        raise ValueError("Count must be an integer from 1 to 12")
    return (from_sign - 1 + count - 1) % 12 + 1


def aspected_signs(graha: str, from_sign: int) -> tuple[SignAspect, ...]:
    """Signs a classical graha in `from_sign` fully aspects, in count order."""
    counts = _counts(graha)
    return tuple(
        SignAspect(graha, from_sign, count, sign_at_count(from_sign, count))
        for count in counts
    )


def sign_aspects(longitudes: Mapping[str, float]) -> tuple[SignAspect, ...]:
    """Signs aspected by each classical graha present, following mapping order."""
    return tuple(
        aspect
        for graha, longitude in _classical(longitudes)
        for aspect in aspected_signs(graha, sign_number(longitude))
    )


def graha_aspects(longitudes: Mapping[str, float]) -> tuple[GrahaAspect, ...]:
    """Every classical graha that fully aspects another by sign, in mapping order."""
    present = [(graha, sign_number(longitude)) for graha, longitude in _classical(longitudes)]
    return tuple(
        GrahaAspect(
            aspecting=aspecting,
            aspected=aspected,
            count=aspect.count,
            from_sign=aspect.from_sign,
            target_sign=aspect.target_sign,
        )
        for aspecting, from_sign in present
        for aspect in aspected_signs(aspecting, from_sign)
        for aspected, target_sign in present
        if aspected != aspecting and target_sign == aspect.target_sign
    )


def _counts(graha: str) -> tuple[int, ...]:
    try:
        return FULL_ASPECT_COUNTS[graha]
    except KeyError:
        raise ValueError(f"Full aspects are defined only for {CLASSICAL_GRAHAS}") from None


def _classical(longitudes: Mapping[str, float]) -> list[tuple[str, float]]:
    return [(name, value) for name, value in longitudes.items() if name in FULL_ASPECT_COUNTS]


def _check_sign(sign: int) -> None:
    if isinstance(sign, bool) or not isinstance(sign, int) or not 1 <= sign <= 12:
        raise ValueError("Sign must be an integer from 1 to 12")
