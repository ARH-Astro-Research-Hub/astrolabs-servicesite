from math import inf, nan, nextafter

import pytest

from app.astro_core.longitude import normalize_longitude, zodiac_placement


def test_normalization_rejects_nonfinite_and_preserves_wrap_side():
    assert normalize_longitude(-1) == 359
    assert normalize_longitude(720) == 0
    assert normalize_longitude(nextafter(0, -inf)) == nextafter(360, -inf)
    for value in (inf, -inf, nan):
        with pytest.raises(ValueError):
            normalize_longitude(value)


def test_half_open_boundaries_and_reference_lords():
    for index in range(1, 108):
        boundary = index * 10 / 3
        at = zodiac_placement(boundary)
        before = zodiac_placement(nextafter(boundary, -inf))
        assert (at.nakshatra_num, at.pada) == (index // 4 + 1, index % 4 + 1)
        assert (before.nakshatra_num, before.pada) == (
            (index - 1) // 4 + 1,
            (index - 1) % 4 + 1,
        )
        if index % 9 == 0:
            assert at.rashi_num == before.rashi_num + 1
            assert at.degree_in_rashi == 0

    first = zodiac_placement(360)
    assert (first.rashi, first.rashi_lord) == ("Aries", "Mars")
    assert (first.nakshatra, first.nakshatra_lord, first.pada) == ("Ashwini", "Ketu", 1)
    assert first.degree_in_nakshatra == 0

    last = zodiac_placement(nextafter(360, -inf))
    assert (last.nakshatra, last.nakshatra_lord, last.pada) == ("Revati", "Mercury", 4)
