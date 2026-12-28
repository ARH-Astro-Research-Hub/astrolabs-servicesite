from copy import deepcopy
from unittest.mock import patch

import pytest
from sample_data import PAYLOAD
from test_birthchart import sample

from app.models.planets import CHART_BODIES, TRADITIONAL_GRAHAS
from app.repositories.charts import canonical_inputs
from app.schemas import BirthChartRequest
from app.services.birthchart.outer_planets import (
    calculate_ephemeris,
    parse_outer_planets,
)
from app.services.vedastro_client import AstrologyUnavailable


def test_captured_outer_positions():
    planets = parse_outer_planets(sample("outer_ephemeris"), sample("ayanamsa"), 11)
    assert set(planets) == {"Uranus", "Neptune", "Pluto"}
    assert planets["Uranus"].longitude == pytest.approx(260.7269663879832)
    assert planets["Uranus"].rashi == "Sagittarius"
    assert planets["Uranus"].house == 11
    assert planets["Pluto"].rashi == "Libra"
    assert all(1 <= p.pada <= 4 and not p.is_retrograde for p in planets.values())


def test_wraparound_retrograde_and_ayanamsa():
    data = sample("outer_ephemeris")
    row = next(r for r in data["positions"] if r["object"] == "Uranus")
    row["longitudeDegrees"] = 5
    row["longitudeDegreesPerDay"] = -0.01
    result = parse_outer_planets(data, {"TotalDegrees": "25"}, 1)["Uranus"]
    assert result.longitude == 340 and result.rashi == "Pisces" and result.house == 12
    assert result.is_retrograde
    other = parse_outer_planets(data, {"TotalDegrees": "22"}, 1)["Uranus"]
    assert other.longitude == 343


@pytest.mark.parametrize(
    "failure", ["missing", "duplicate", "speed", "zodiac", "frame"]
)
def test_invalid_provider_data_rejected(failure):
    data = deepcopy(sample("outer_ephemeris"))
    if failure == "missing":
        data["positions"] = [r for r in data["positions"] if r["object"] != "Pluto"]
    elif failure == "duplicate":
        data["positions"].append(deepcopy(data["positions"][-1]))
    elif failure == "speed":
        data["positions"][-1]["longitudeDegreesPerDay"] = float("nan")
    else:
        data[failure] = "invalid"
    with pytest.raises(ValueError):
        parse_outer_planets(data, sample("ayanamsa"), 11)


def test_cache_version_and_traditional_set():
    assert (
        canonical_inputs(BirthChartRequest(**PAYLOAD), "Lahiri")["calculation_version"]
        == 3
    )
    assert len(CHART_BODIES) == 12 and len(TRADITIONAL_GRAHAS) == 9


def test_sdk_outer_request_and_sanitized_parse_failure():
    with patch(
        "app.services.birthchart.outer_planets.sdk_call",
        side_effect=[sample("outer_ephemeris"), sample("ayanamsa")],
    ) as call:
        result, speeds = calculate_ephemeris(BirthChartRequest(**PAYLOAD), 11)
    assert len(result) == 3 and len(speeds) == 7
    args = call.call_args_list[0].args
    assert args[1] == "EphemerisPositions"
    assert args[2]["objects"][-3:] == ["Uranus", "Neptune", "Pluto"]
    assert args[2]["time"] == "1992-10-25T14:30:00+05:30"
    with (
        patch(
            "app.services.birthchart.outer_planets.sdk_call",
            side_effect=[{}, sample("ayanamsa")],
        ),
        pytest.raises(AstrologyUnavailable),
    ):
        calculate_ephemeris(BirthChartRequest(**PAYLOAD), 11)
