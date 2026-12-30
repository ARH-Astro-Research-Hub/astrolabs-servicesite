from datetime import date, timedelta

import pytest
from sample_data import PAYLOAD
from test_birthchart import sample

from app.astro_core.longitude import SIGNS
from app.schemas import BirthChartRequest
from app.services import transits
from app.services.birthchart import outer_planets, service
from app.services.dossier import build_chart_dossier, dossier_facts
from scripts.build_transit_table import build_intervals


@pytest.fixture
def chart(monkeypatch):
    responses = {
        "AllPlanetLongitude": "all_planet_longitude",
        "AllHouseLongitudes": "house_longitudes",
        "DasaForLife": "dasha",
        "BhinnashtakavargaChart": "bav",
        "call": "outer_ephemeris",
        "AyanamsaDegree": "ayanamsa",
    }

    def sdk_call(method, *args, **kwargs):
        return sample(responses[method.__name__])

    monkeypatch.setattr(service, "sdk_call", sdk_call)
    monkeypatch.setattr(outer_planets, "sdk_call", sdk_call)
    data = service.calculate_birthchart(BirthChartRequest(**PAYLOAD))
    data.calculation_metadata.ayanamsa = "Lahiri"
    return data


def intervals(planet):
    return [item for item in transits._table().intervals if item[0] == planet]


def test_table_is_complete_and_contiguous():
    table = transits._table()
    assert (table.ayanamsa, table.first, table.last) == (
        "Lahiri", date(1950, 1, 1), date(2099, 12, 31),
    )
    for planet, orbit_years in (("Saturn", 29.46), ("Jupiter", 11.86)):
        rows = intervals(planet)
        assert rows[0][2] == table.first and rows[-1][3] == table.last
        for (_, sign, start, end), following in zip(rows, rows[1:]):
            assert start < end == following[2]
            # Neighbouring signs only: forward, or back again during retrograde.
            step = (SIGNS.index(following[1]) - SIGNS.index(sign)) % 12
            assert step in (1, 11), (planet, following)
        forward = sum(
            1 if (SIGNS.index(b[1]) - SIGNS.index(a[1])) % 12 == 1 else -1
            for a, b in zip(rows, rows[1:])
        )
        assert abs(forward - 150 / orbit_years * 12) < 3


def test_known_ingresses():
    saturn = {(sign, start) for _, sign, start, _ in intervals("Saturn")}
    assert ("Aquarius", date(2023, 1, 17)) in saturn
    assert ("Pisces", date(2025, 3, 29)) in saturn
    assert ("Gemini", date(2025, 5, 14)) in {(s, d) for _, s, d, _ in intervals("Jupiter")}


def test_houses_and_bindus_come_from_the_chart(chart):
    chapters = transits.get_transit_chapters(chart, date(2026, 12, 30))
    lagna = chart.lagna.position.rashi_num
    moon = chart.planets["Moon"].position.rashi_num
    assert [c.start for c in chapters] == sorted(c.start for c in chapters)
    for chapter in chapters:
        sign = SIGNS.index(chapter.sign) + 1
        assert chapter.house_from_lagna == (sign - lagna) % 12 + 1
        assert chapter.house_from_moon == (sign - moon) % 12 + 1
        assert chapter.sav == chart.sav[sign - 1]
        assert chapter.bav == chart.bav[chapter.planet][sign - 1]
        assert chapter.sav_flag == (
            "STRONG" if chapter.sav >= 30 else "WEAK" if chapter.sav <= 25 else None
        )
        assert chapter.bav_flag == (
            "HIGH" if chapter.bav >= 5 else "LOW" if chapter.bav <= 2 else None
        )
    current = {c.planet: c for c in chapters if c.is_current}
    assert set(current) == {"Saturn", "Jupiter"}
    assert current["Saturn"].sign == "Pisces"
    # Lagna is Aquarius in this fixture, so Pisces is the 2nd house from it.
    assert chart.lagna.rashi == "Aquarius" and current["Saturn"].house_from_lagna == 2


def test_lookback_window_and_boundary_day(chart):
    day = date(2025, 3, 29)
    chapters = transits.get_transit_chapters(chart, day, lookback_years=1)
    saturn = [c for c in chapters if c.planet == "Saturn"]
    # On an ingress day the new sign is current and the old one has ended.
    assert [(c.sign, c.is_current) for c in saturn] == [("Aquarius", False), ("Pisces", True)]
    assert all(c.end > date(2024, 3, 29) and c.start <= day for c in chapters)


def test_retrograde_reentry_is_a_separate_chapter(chart):
    signs = [
        c.sign
        for c in transits.get_transit_chapters(chart, date(2023, 6, 1))
        if c.planet == "Saturn"
    ]
    # Saturn entered Aquarius in 2022, returned to Capricorn, then re-entered.
    assert signs[-3:] == ["Aquarius", "Capricorn", "Aquarius"]


def test_outside_the_table_or_another_ayanamsa(chart):
    for day in (date(1949, 12, 31), date(2100, 1, 1)):
        assert transits.get_transit_chapters(chart, day) == []
    assert transits.get_transit_chapters(chart, date(1950, 1, 1))
    last = transits.get_transit_chapters(chart, date(2099, 12, 31))
    assert sum(c.is_current for c in last) == 2
    chart.calculation_metadata.ayanamsa = "Raman"
    assert transits.get_transit_chapters(chart, date(2026, 1, 1)) == []


def test_dossier_lists_transits_last(chart):
    dossier = build_chart_dossier(chart, date(2026, 12, 30))
    block = dossier.split("Recent & Active Transits (Saturn & Jupiter)\n")[1].splitlines()
    assert any(line.startswith("Saturn | Pisces [2025-03-29 to ") and "CURRENT" in line
               for line in block)
    assert set(block) <= set(dossier_facts(dossier))
    assert "Recent & Active" not in build_chart_dossier(chart, date(2100, 1, 1))


def test_generator_finds_a_dip_between_weekly_samples():
    first, last = date(2000, 1, 1), date(2000, 2, 29)

    def longitude(day):
        # Just past 30 degrees, dipping back for three days between weekly samples.
        offset = (day - first).days
        return 29.9 if offset < 10 or 17 <= offset < 20 else 30.1

    result = build_intervals("Saturn", longitude, first, last)
    assert [(r["sign"], r["start"]) for r in result] == [
        ("Aries", "2000-01-01"),
        # The date is the day the planet crossed, one before the first new sample.
        ("Taurus", str(first + timedelta(days=9))),
        ("Aries", str(first + timedelta(days=16))),
        ("Taurus", str(first + timedelta(days=19))),
    ]
    assert result[-1]["end"] == str(last)
