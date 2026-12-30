"""Saturn and Jupiter sign transits from a precomputed VedAstro table."""

import json
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path

from app.astro_core.longitude import SIGNS
from app.models.chart import ChartData

TABLE_PATH = Path(__file__).resolve().parents[1] / "data" / "transits_ju_sa_1950_2099.json"


@dataclass(frozen=True)
class TransitChapter:
    planet: str
    sign: str
    start: date
    end: date
    is_current: bool
    house_from_lagna: int
    house_from_moon: int
    sav: int
    sav_flag: str | None
    bav: int
    bav_flag: str | None


@dataclass(frozen=True)
class _Table:
    ayanamsa: str
    first: date
    last: date
    intervals: tuple[tuple[str, str, date, date], ...]


def _load(path: Path) -> _Table:
    data = json.loads(path.read_text())
    first, last = (date.fromisoformat(value) for value in data["range"])
    intervals = sorted(
        (
            (
                item["planet"],
                item["sign"],
                date.fromisoformat(item["start"]),
                date.fromisoformat(item["end"]),
            )
            for item in data["intervals"]
        ),
        key=lambda item: (item[2], item[0]),
    )
    return _Table(data["ayanamsa"], first, last, tuple(intervals))


@lru_cache
def _table() -> _Table:
    return _load(TABLE_PATH)


# Load with the module, except while the generator is creating the file.
if TABLE_PATH.exists():
    _table()


def _years_before(day: date, years: int) -> date:
    try:
        return day.replace(year=day.year - years)
    except ValueError:  # 29 February
        return day.replace(year=day.year - years, day=28)


def get_transit_chapters(
    chart: ChartData, reference_date: date, lookback_years: int = 4
) -> list[TransitChapter]:
    """Intervals overlapping the lookback window, oldest first. Empty outside the table."""
    table = _table()
    # The table is sidereal for one ayanamsa; do not mix it with another chart's.
    if not table.first <= reference_date <= table.last or (
        chart.calculation_metadata.ayanamsa not in (None, table.ayanamsa)
    ):
        return []
    window_start = _years_before(reference_date, lookback_years)
    lagna = chart.lagna.position.rashi_num
    moon = chart.planets["Moon"].position.rashi_num
    chapters = []
    for planet, sign, start, end in table.intervals:
        # An interval ends on the day the next one starts; the last includes its end.
        ongoing = end > reference_date or end == table.last
        if start > reference_date or not (end > window_start or ongoing):
            continue
        index = SIGNS.index(sign)
        sav = chart.sav[index]
        bav = chart.bav[planet][index]
        chapters.append(
            TransitChapter(
                planet=planet,
                sign=sign,
                start=start,
                end=end,
                is_current=ongoing,
                house_from_lagna=(index + 1 - lagna) % 12 + 1,
                house_from_moon=(index + 1 - moon) % 12 + 1,
                sav=sav,
                sav_flag="STRONG" if sav >= 30 else "WEAK" if sav <= 25 else None,
                bav=bav,
                bav_flag="HIGH" if bav >= 5 else "LOW" if bav <= 2 else None,
            )
        )
    return chapters
