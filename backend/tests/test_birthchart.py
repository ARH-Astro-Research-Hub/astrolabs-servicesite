import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sample_data import PAYLOAD
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

from app import config
from app.controllers.auth.router import require_user
from app.database import get_session
from app.main import app
from app.models.chart import AshtakavargaData
from app.models.entities import Base
from app.repositories.charts import canonical_inputs, input_hash
from app.schemas import BirthChartRequest
from app.services.birthchart import cache
from app.services.birthchart.parsers import (
    parse_ashtakavarga,
    parse_dasha,
    parse_houses,
    parse_longitudes,
    parse_planet,
)
from app.services.birthchart.service import calculate_birthchart
from app.services.vedastro_client import AstrologyTimeout, initialize_sdk

FIXTURES = Path(__file__).parent / "fixtures"


def sample(name):
    return json.loads((FIXTURES / f"{name}.json").read_text())


def test_real_response_parsers():
    planet = parse_planet("Sun", sample("planets"))
    assert planet.rashi == "Libra" and planet.pada == 1 and not planet.is_retrograde
    assert planet.position.nakshatra_lord == "Rahu"
    assert planet.position.rashi_lord == "Venus"
    assert planet.position.degree_in_nakshatra == pytest.approx(1.77555555555557)
    assert planet.legacy_placement_matches_longitude
    assert not planet.model_copy(update={"pada": 2}).legacy_placement_matches_longitude
    assert planet.longitude_speed_deg_per_day == pytest.approx(0.9974512918939419)
    lagna, houses = parse_houses(sample("house_longitudes"), {"Sun": planet})
    assert lagna.rashi == "Aquarius" and houses[9].planets == ["Sun"]
    assert len(houses) == 12 and houses[1].lord == "Saturn"
    periods = parse_dasha(sample("dasha"))
    assert periods[0].planet == "Mars" and periods[0].sub_periods[0].sub_periods
    assert periods[0].start.isoformat() == "1992-10-25T14:30:00+05:30"
    ashta = parse_ashtakavarga(sample("bav"))
    assert len(ashta.bav) == 7 and sum(ashta.sav) == 337
    assert ashta.sav == sample("sav")["Sarvashtakavarga"]["Rows"]
    longitudes = parse_longitudes(sample("all_planet_longitude"))
    assert longitudes["Sun"] == pytest.approx(planet.longitude, abs=1 / 3600)


def test_bulk_orchestration():
    def provider(url, **kwargs):
        name = url.rsplit("/", 1)[-1]
        mapping = {
            "AllPlanetLongitude": "all_planet_longitude",
            "EphemerisPositions": "outer_ephemeris",
            "AyanamsaDegree": "ayanamsa",
            "AllHouseLongitudes": "house_longitudes",
            "DasaForLife": "dasha",
            "BhinnashtakavargaChart": "bav",
        }
        response = Mock()
        response.json.return_value = {
            "Status": "Pass",
            "Payload": {name: sample(mapping[name])},
        }
        return response

    with patch("vedastro.calculate.requests.post", side_effect=provider) as post:
        chart = calculate_birthchart(BirthChartRequest(**PAYLOAD))
    assert len(chart.planets) == 12
    assert set(chart.planets) >= {"Uranus", "Neptune", "Pluto"}
    assert len(chart.bav) == 7
    assert all(name not in {"Uranus", "Neptune", "Pluto"} for name in chart.bav)
    assert post.call_count == 6
    assert chart.planets["Sun"].position == parse_planet("Sun", sample("planets")).position.model_copy(
        update={"longitude": chart.planets["Sun"].longitude, "degree_in_rashi": chart.planets["Sun"].position.degree_in_rashi, "degree_in_nakshatra": chart.planets["Sun"].position.degree_in_nakshatra}
    )
    assert chart.planets["Rahu"].longitude_speed_deg_per_day is None
    assert not chart.planets["Rahu"].is_retrograde
    birth = BirthChartRequest(**PAYLOAD)
    assert chart.planets["Uranus"].longitude_speed_deg_per_day is not None
    row = SimpleNamespace(
        **dict.fromkeys(cache.CHART_SECTIONS),
        input_hash="cached",
        ayanamsa="Lahiri",
        birth_inputs=canonical_inputs(birth, "Lahiri"),
    )
    with patch.object(cache, "calculate_birthchart", return_value=chart):
        cache.ensure_full_chart(row, birth)
    assert cache.read_chart(row) == chart
    for position in row.planets.values():
        # Version 2 rows written before A0 have only the legacy position fields.
        position.pop("longitude_speed_deg_per_day")
        assert "position" not in position
    with patch.object(cache, "calculate_birthchart") as calculate:
        legacy = cache.ensure_full_chart(row, birth)
    calculate.assert_not_called()
    assert legacy.calculation_metadata == chart.calculation_metadata
    assert legacy.planets["Sun"].position == chart.planets["Sun"].position
    assert legacy.planets["Sun"].longitude_speed_deg_per_day is None
    row.birth_inputs = {**row.birth_inputs, "calculation_version": 2}
    old = cache.read_chart(row).calculation_metadata
    assert old.traditional_longitude_source == "AllPlanetData.PlanetNirayanaLongitude"
    row.birth_inputs = canonical_inputs(birth, "Lahiri")

    app.dependency_overrides[get_session] = lambda: MagicMock()
    app.dependency_overrides[require_user] = uuid4
    try:
        with (
            TestClient(app) as client,
            patch.object(cache, "locked_calculation", return_value=row),
            patch("vedastro.calculate.requests.post") as cached_post,
        ):
            response = client.post("/api/v1/astrology/birthchart", json=PAYLOAD)
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 200
    cached_post.assert_not_called()
    cached = response.json()
    assert cached["input_hash"] == "cached"
    metadata = cached["data"]["calculation_metadata"]
    assert metadata["birth_instant_utc"] == "1992-10-25T09:00:00Z"
    assert cached["data"]["planets"]["Sun"]["position"]["nakshatra_lord"] == "Rahu"
    assert cached["data"]["planets"]["Sun"]["longitude_speed_deg_per_day"] is None
    assert all(c.kwargs["json"]["Ayanamsa"] == "Lahiri" for c in post.call_args_list)
    dasa_call = next(
        c for c in post.call_args_list if c.args[0].endswith("DasaForLife")
    )
    assert dasa_call.kwargs["json"]["system"] == "VimshottariJanma"
    assert dasa_call.kwargs["json"]["depth"] == 3


def test_startup_reads_config_once(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    monkeypatch.setattr(config, "CONFIG_PATH", path)
    path.write_text('{"ayanamsa":"Raman"}')
    from app.services.vedastro_client import Calculate

    with patch.object(Calculate, "SetAyanamsa", wraps=Calculate.SetAyanamsa) as setter:
        assert initialize_sdk() == "Raman"
        path.write_text('{"ayanamsa":"Lahiri"}')
        assert Calculate.GetAyanamsa() == "Raman"
        assert setter.call_count == 1
    initialize_sdk()


def test_hash_normalization():
    birth = BirthChartRequest(**PAYLOAD)
    renamed = birth.model_copy(update={"location_name": "Self"})
    utc = birth.model_copy(update={"birth_time": "09:00", "timezone_offset": "+00:00"})
    assert (
        input_hash(birth, "Lahiri")
        == input_hash(renamed, "Lahiri")
        == input_hash(utc, "Lahiri")
    )
    assert input_hash(birth, "Lahiri") != input_hash(birth, "Raman")
    assert input_hash(birth, "Lahiri") != input_hash(
        birth.model_copy(update={"latitude": 20}), "Lahiri"
    )


def test_section_cache_and_reuse():
    row = SimpleNamespace(input_hash="hash", bav=None, sav=None)
    session = Mock()
    session.begin.return_value.__enter__ = Mock()
    session.begin.return_value.__exit__ = Mock(return_value=False)
    data = parse_ashtakavarga(sample("bav"))
    with (
        patch.object(cache, "locked_calculation", return_value=row),
        patch.object(cache, "calculate_ashtakavarga", return_value=data) as calc,
    ):
        for _ in range(2):
            key, result = cache.get_cached_chart(
                session, BirthChartRequest(**PAYLOAD), "Lahiri", True
            )
            assert key == "hash" and result == data
        calc.assert_called_once()


def test_controllers():
    app.dependency_overrides[get_session] = lambda: Mock()
    app.dependency_overrides[require_user] = uuid4
    data = parse_ashtakavarga(sample("bav"))
    try:
        with (
            TestClient(app) as client,
            patch(
                "app.services.ashtakavarga.service.get_cached_chart",
                return_value=("hash", data),
            ),
        ):
            assert (
                client.post("/api/v1/astrology/ashtakavarga", json=PAYLOAD).json()[
                    "data"
                ]["sav"]
                == data.sav
            )
            result = client.post("/api/v1/astrology/ashtakavarga/Sun", json=PAYLOAD)
            assert result.status_code == 200 and result.json()["bav"] == data.bav["Sun"]
            assert (
                client.post(
                    "/api/v1/astrology/ashtakavarga/Rahu", json=PAYLOAD
                ).status_code
                == 422
            )
        with (
            TestClient(app) as client,
            patch(
                "app.controllers.birthchart.router.get_cached_chart",
                side_effect=AstrologyTimeout,
            ),
        ):
            assert (
                client.post("/api/v1/astrology/birthchart", json=PAYLOAD).status_code
                == 504
            )
    finally:
        app.dependency_overrides.clear()


def test_postgres_schema():
    assert set(Base.metadata.tables) == {
        "users",
        "profiles",
        "chart_calculations",
        "credentials",
        "login_sessions",
        "reports",
        "report_feedback",
    }
    sql = "\n".join(
        str(CreateTable(t).compile(dialect=postgresql.dialect()))
        for t in Base.metadata.sorted_tables
    )
    assert "JSONB" in sql and "UNIQUE (input_hash)" in sql
    assert "FOREIGN KEY(calculation_id)" in sql and "FOREIGN KEY(user_id)" in sql


def test_bad_ashtakavarga_and_dasha_rejected():
    sav = sample("sav")
    sav["Sarvashtakavarga"]["Rows"][0] = 0
    with pytest.raises(ValueError):
        AshtakavargaData(bav=parse_ashtakavarga(sample("bav")).bav, sav=sav["Sarvashtakavarga"]["Rows"])
    dasha = sample("dasha")
    dasha["Periods"][1]["ParentId"] = 999999
    with pytest.raises((ValueError, StopIteration)):
        parse_dasha(dasha)
