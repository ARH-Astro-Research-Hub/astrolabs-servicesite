"""Format calculated chart facts for use in a text prompt."""

from datetime import date, datetime, time, timezone

from app.astro_core.aspects import FULL_ASPECT_COUNTS, sign_at_count
from app.astro_core.longitude import SIGNS
from app.models.chart import ChartData, DashaPeriod
from app.models.planets import TRADITIONAL_GRAHAS
from app.services.transits import TransitChapter, get_transit_chapters


def readable_date(moment: date) -> str:
    """'3 Apr 2016'. The model quotes dossier dates verbatim, so no machine timestamps."""
    return f"{moment.day} {moment:%b %Y}"


HEADINGS = (
    "Lagna & Core Identity",
    "Planets & Derived Relationships",
    "Active & Upcoming Dasha Stack",
    "Ashtakavarga Summary (SAV & Key BAV)",
    "Recent & Active Transits (Saturn & Jupiter)",
)


def dossier_facts(dossier: str) -> list[str]:
    """Every line that states something about the chart; reports may cite only these."""
    return list(dict.fromkeys(
        line for line in dossier.splitlines() if line and line not in HEADINGS
    ))


def transit_line(chapter: TransitChapter) -> str:
    current = " CURRENT" if chapter.is_current else ""
    sav = f"{chapter.sav} {chapter.sav_flag}" if chapter.sav_flag else str(chapter.sav)
    bav = f"{chapter.bav} {chapter.bav_flag}" if chapter.bav_flag else str(chapter.bav)
    return (
        f"{chapter.planet} | {chapter.sign} [{chapter.start} to {chapter.end}]{current} | "
        f"H{chapter.house_from_lagna} from Lagna, H{chapter.house_from_moon} from Moon | "
        f"SAV: {sav} | {chapter.planet} BAV: {bav}"
    )


def build_chart_dossier(chart: ChartData, reference_date: date | None = None) -> str:
    """Render the supplied chart, evaluating dasha periods at midnight UTC."""
    day = reference_date or datetime.now(timezone.utc).date()
    instant = datetime.combine(day, time.min, tzinfo=timezone.utc)
    houses = [chart.houses[number] for number in range(1, 13)]
    positions = {name: chart.planets[name].position for name in TRADITIONAL_GRAHAS}
    lagna = chart.lagna.position
    lagna_lord = chart.planets[lagna.rashi_lord]
    lines = [
        HEADINGS[0],
        f"Lagna: {lagna.rashi} ({lagna.degree_in_rashi:.2f}°) | {lagna.nakshatra} P{lagna.pada}",
        f"Lagna lord: {lagna_lord.name} in H{lagna_lord.house} "
        f"({positions[lagna_lord.name].rashi})",
        "",
        HEADINGS[1],
    ]
    aspects = []
    for name, position in positions.items():
        planet = chart.planets[name]
        rules = [house.house_num for house in houses if house.lord == name]
        dispositor = chart.planets[position.rashi_lord]
        retrograde = "Y" if planet.is_retrograde else "N"
        lines.append(
            f"{name} | House {planet.house} | {position.rashi} ({position.degree_in_rashi:.2f}°) | "
            f"{position.nakshatra} P{position.pada} (lord: {position.nakshatra_lord}) | "
            f"Retro: {retrograde} | Rules Houses: {rules} | "
            f"Dispositor: {dispositor.name} (in H{dispositor.house})"
        )
        targets = ", ".join(
            f"H{sign_at_count(planet.house, count)}"
            for count in FULL_ASPECT_COUNTS.get(name, (7,))
        )
        aspects.append(f"{name} aspects {targets}")
    conjunctions = []
    for house in houses:
        members = [name for name in house.planets if name in positions]
        if len(members) >= 2:
            conjunctions.append(f"Conjunction in H{house.house_num}: {', '.join(members)}")
    lines.extend(conjunctions or ["Conjunctions: None"])
    lines.extend(aspects)

    mahadashas = chart.dasha_tree
    antardashas = [(sub, period) for period in mahadashas for sub in period.sub_periods]
    previous_maha = max(
        (period for period in mahadashas if period.end <= instant),
        key=lambda period: period.end,
        default=None,
    )
    previous_antar = max(
        ((sub, parent) for sub, parent in antardashas if sub.end <= instant),
        key=lambda pair: pair[0].end,
        default=None,
    )

    def active(periods: list[DashaPeriod]) -> DashaPeriod | None:
        return next(
            (period for period in periods if period.start <= instant < period.end), None
        )

    def describe(period: DashaPeriod | None) -> str:
        if period is None:
            return "Unavailable"
        start = readable_date(period.start.astimezone(timezone.utc))
        end = readable_date(period.end.astimezone(timezone.utc))
        return f"{period.planet} ({start} to {end})"

    maha = active(mahadashas)
    antar = active(maha.sub_periods) if maha else None
    pratyantar = active(antar.sub_periods) if antar else None
    upcoming = sorted(
        ((sub, parent) for sub, parent in antardashas if sub.start > instant),
        key=lambda pair: pair[0].start,
    )[:2]
    previous = (
        f"{previous_antar[1].planet} / {describe(previous_antar[0])}"
        if previous_antar
        else "Unavailable"
    )
    lines.extend([
        "",
        HEADINGS[2],
        f"Reference date: {readable_date(day)}",
        f"Previous Mahadasha: {describe(previous_maha)}",
        f"Previous Antardasha (Mahadasha / Antardasha): {previous}",
        f"Current Mahadasha: {describe(maha)}",
        f"Current Antardasha: {describe(antar)}",
        f"Current Pratyantardasha: {describe(pratyantar)}",
        *(
            f"Next Antardasha (Mahadasha / Antardasha): {parent.planet} / {describe(sub)}"
            for sub, parent in upcoming
        ),
    ])

    sav = []
    for house in houses:
        score = chart.sav[house.rashi_num - 1]
        flag = " STRONG" if score >= 30 else " WEAK" if score <= 25 else ""
        sav.append(f"SAV H{house.house_num} {house.rashi}: {score}{flag}")
    natal_bav = []
    for name, scores in chart.bav.items():
        house = chart.houses[chart.planets[name].house]
        natal_bav.append(
            f"BAV {name} in own natal house H{house.house_num} {house.rashi}: "
            f"{scores[house.rashi_num - 1]}"
        )
    lines.extend([
        "",
        HEADINGS[3],
        *sav,
        *natal_bav,
    ])
    for name in ("Saturn", "Jupiter"):
        flagged = [
            f"{name} BAV in {sign}: {score} {'HIGH' if score >= 5 else 'LOW'}"
            for sign, score in zip(SIGNS, chart.bav[name])
            if score >= 5 or score <= 2
        ]
        lines.extend(flagged or [f"{name} BAV by sign: no high or low signs"])
    if chapters := get_transit_chapters(chart, day):
        lines.extend(["", HEADINGS[4], *map(transit_line, chapters)])
    return "\n".join(lines)


if __name__ == "__main__":
    import json
    from pathlib import Path

    from app.services.birthchart.outer_planets import parse_outer_planets
    from app.services.birthchart.parsers import (
        parse_ashtakavarga, parse_dasha, parse_houses, parse_planet,
    )

    fixtures = Path(__file__).resolve().parents[2] / "tests" / "fixtures"
    sample = {path.stem: json.loads(path.read_text()) for path in fixtures.glob("*.json")}
    planets = {name: parse_planet(name, sample["planets"]) for name in TRADITIONAL_GRAHAS}
    lagna, _ = parse_houses(sample["house_longitudes"], planets)
    planets.update(parse_outer_planets(sample["outer_ephemeris"], sample["ayanamsa"], lagna.rashi_num))
    _, houses = parse_houses(sample["house_longitudes"], planets)
    dashas = parse_dasha(sample["dasha"])
    chart = ChartData(
        calculation_metadata={"ayanamsa": "Lahiri", "birth_instant_utc": dashas[0].start},
        lagna=lagna, planets=planets, houses=houses, dasha_tree=dashas,
        **parse_ashtakavarga(sample["bav"]).model_dump(),
    )
    print(build_chart_dossier(chart, date(2026, 12, 25)))
