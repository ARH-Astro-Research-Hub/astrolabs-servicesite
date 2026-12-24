from app.models.chart import CalculationMetadata, ChartData
from app.models.planets import TRADITIONAL_GRAHAS
from app.services.birthchart.outer_planets import calculate_outer_planets
from app.services.birthchart.parsers import (
    parse_ashtakavarga,
    parse_dasha,
    parse_houses,
    parse_planet,
)
from app.services.vedastro_client import (
    AstrologyUnavailable,
    Calculate,
    PlanetName,
    birth_moment,
    provider_calculation,
    sdk_call,
)


@provider_calculation
def calculate_ashtakavarga(birth):
    moment = birth_moment(birth)
    bav = sdk_call(Calculate.BhinnashtakavargaChart, moment)
    sav = sdk_call(Calculate.SarvashtakavargaChart, moment)
    try:
        return parse_ashtakavarga(bav, sav)
    except (KeyError, TypeError, ValueError) as exc:
        raise AstrologyUnavailable from exc


@provider_calculation
def calculate_dasha(birth):
    try:
        return parse_dasha(
            sdk_call(
                Calculate.DasaForLife, birth_moment(birth), "VimshottariJanma", depth=3
            )
        )
    except (KeyError, TypeError, ValueError, StopIteration) as exc:
        raise AstrologyUnavailable from exc


@provider_calculation
def calculate_birthchart(birth, ashtakavarga=None, *, dasha=None):
    moment = birth_moment(birth)
    try:
        planets = {
            name: parse_planet(
                name, sdk_call(Calculate.AllPlanetData, PlanetName[name], moment)
            )
            for name in TRADITIONAL_GRAHAS
        }
        lagna, houses = parse_houses(
            sdk_call(Calculate.AllHouseLongitudes, moment), planets
        )
        planets.update(calculate_outer_planets(birth, lagna.rashi_num))
        # Rebuild house membership with all twelve display bodies.
        for house in houses.values():
            house.planets = [
                planet.name
                for planet in planets.values()
                if planet.house == house.house_num
            ]
        if dasha is None:
            dasha = calculate_dasha(birth)
        ashta = ashtakavarga or calculate_ashtakavarga(birth)
        return ChartData(
            calculation_metadata=CalculationMetadata(
                ayanamsa=Calculate.GetAyanamsa(),
                birth_instant_utc=birth.utc_instant(),
            ),
            lagna=lagna,
            planets=planets,
            houses=houses,
            dasha_tree=dasha,
            **ashta.model_dump(),
        )
    except (KeyError, TypeError, ValueError, StopIteration) as exc:
        raise AstrologyUnavailable from exc
