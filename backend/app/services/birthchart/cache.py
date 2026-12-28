from pydantic import TypeAdapter

from app.models.chart import AshtakavargaData, CalculationMetadata, ChartData, DashaPeriod
from app.repositories.charts import locked_calculation
from app.services.birthchart.service import (
    calculate_ashtakavarga,
    calculate_birthchart,
    calculate_dasha,
)

CHART_SECTIONS = ("lagna", "planets", "houses", "dasha_tree", "bav", "sav")
DASHA_TREE = TypeAdapter(list[DashaPeriod])


def read_chart(row):
    version = row.birth_inputs["calculation_version"]
    sources = {}
    if version < 3:
        sources = {
            "traditional_longitude_source": "AllPlanetData.PlanetNirayanaLongitude",
            "traditional_speed_source": "AllPlanetData.PlanetSpeed",
        }
    return ChartData(
        calculation_metadata=CalculationMetadata(
            ayanamsa=row.ayanamsa,
            birth_instant_utc=row.birth_inputs["instant"],
            cache_version=version,
            **sources,
        ),
        **{key: getattr(row, key) for key in CHART_SECTIONS},
    )


def ensure_full_chart(row, birth):
    if all(getattr(row, key) is not None for key in CHART_SECTIONS):
        return read_chart(row)
    ashta = read_ashtakavarga(row)
    dasha = (
        DASHA_TREE.validate_python(row.dasha_tree)
        if row.dasha_tree is not None
        else None
    )
    chart = calculate_birthchart(birth, ashta, dasha=dasha)
    serialized = chart.model_dump(mode="json", exclude_computed_fields=True)
    for key in CHART_SECTIONS:
        setattr(row, key, serialized[key])
    return chart


def read_ashtakavarga(row):
    if row.bav is not None and row.sav is not None:
        return AshtakavargaData(bav=row.bav, sav=row.sav)
    return None


def get_cached_chart(session, birth, ayanamsa, ashtakavarga_only=False):
    with session.begin():
        row = locked_calculation(session, birth, ayanamsa)
        if ashtakavarga_only:
            data = read_ashtakavarga(row)
            if data is None:
                data = calculate_ashtakavarga(birth)
                row.bav, row.sav = data.bav, data.sav
        else:
            data = ensure_full_chart(row, birth)
        key = row.input_hash
    return key, data


def get_cached_dasha(session, birth, ayanamsa):
    with session.begin():
        row = locked_calculation(session, birth, ayanamsa)
        if row.dasha_tree is None:
            periods = calculate_dasha(birth)
            row.dasha_tree = DASHA_TREE.dump_python(periods, mode="json")
        else:
            periods = DASHA_TREE.validate_python(row.dasha_tree)
        key = row.input_hash
    return key, periods
