from app.models.chart import CalculationMetadata, ChartData, PlanetPosition
from app.services.birthchart.outer_planets import calculate_ephemeris
from app.services.birthchart.parsers import (
    parse_ashtakavarga,
    parse_dasha,
    parse_houses,
    parse_longitudes,
    lagna_from_longitude,
)
from app.services.vedastro_client import (
    AstrologyUnavailable,
    Calculate,
    birth_moment,
    provider_calculation,
    sdk_call,
)


@provider_calculation
def calculate_ashtakavarga(birth):
    moment = birth_moment(birth)
    bav = sdk_call(Calculate.BhinnashtakavargaChart, moment)
    try:
        return parse_ashtakavarga(bav)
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
        longitudes = parse_longitudes(
            sdk_call(Calculate.AllPlanetLongitude, moment)
        )
        lagna, houses = parse_houses(
            sdk_call(Calculate.AllHouseLongitudes, moment), {}
        )
        outer, speeds = calculate_ephemeris(birth, lagna.rashi_num)
        planets = {}
        for name, longitude in longitudes.items():
            position = lagna_from_longitude(longitude)
            speed = speeds.get(name)
            planets[name] = PlanetPosition(
                **position.model_dump(exclude_computed_fields=True),
                name=name,
                house=(position.rashi_num - lagna.rashi_num) % 12 + 1,
                is_retrograde=speed is not None and speed < 0,
                longitude_speed_deg_per_day=speed,
            )
        planets.update(outer)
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
