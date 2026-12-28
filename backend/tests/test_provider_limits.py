from unittest.mock import Mock

import pytest
from requests import HTTPError, Response
from test_birthchart import sample

from app.services import vedastro_client as client
from app.services.birthchart.parsers import parse_planet


@pytest.fixture
def clock(monkeypatch):
    now = 100.0

    def advance(seconds):
        nonlocal now
        now += seconds

    monkeypatch.setattr(client, "monotonic", lambda: now)
    monkeypatch.setattr(client, "sleep", advance)
    monkeypatch.setattr(client, "_next_call", 0.0)
    monkeypatch.setattr(client, "_min_interval", 12.5)
    monkeypatch.setattr(client, "_total_timeout", 20.0)
    return advance


def test_nested_calculations_share_pacing_and_deadline(clock):
    calls = []
    original_timeout = client.Calculate.GetTimeout()

    def remote():
        calls.append((client.monotonic(), client.Calculate.GetTimeout()))

    @client.provider_calculation
    def nested():
        client.sdk_call(remote)
        client.sdk_call(remote)

    @client.provider_calculation
    def chart():
        client.sdk_call(remote)
        nested()

    with pytest.raises(client.AstrologyTimeout):
        chart()

    assert calls == [(100.0, 20.0), (112.5, 7.5)]
    assert client.Calculate.GetTimeout() == original_timeout


def test_rate_limit_defers_later_calls_without_retry(clock):
    response = Response()
    response.status_code = 429
    response.headers["Retry-After"] = "30"
    remote = Mock(side_effect=HTTPError(response=response))

    with pytest.raises(client.AstrologyRateLimited):
        client.sdk_call(remote)
    with pytest.raises(client.AstrologyTimeout):
        client.sdk_call(remote)
    remote.assert_called_once()

    clock(30)
    remote.side_effect = None
    client.sdk_call(remote)
    assert remote.call_count == 2


@pytest.mark.parametrize("failures, succeeds", [(1, True), (2, False)])
def test_rate_limit_retries_once_within_deadline(clock, failures, succeeds):
    response = Response()
    response.status_code = 429
    response.headers["Retry-After"] = "5"
    remote = Mock(side_effect=[HTTPError(response=response)] * failures + ["ok"])

    if succeeds:
        assert client.sdk_call(remote) == "ok"
    else:
        with pytest.raises(client.AstrologyRateLimited):
            client.sdk_call(remote)
    assert remote.call_count == 2


def test_late_result_is_rejected(clock):
    with pytest.raises(client.AstrologyTimeout):
        client.sdk_call(lambda: clock(21))


def test_declination_reuses_existing_payload():
    data = sample("planets")
    planet = parse_planet("Sun", data)
    assert planet.equatorial_declination_deg == pytest.approx(-17.27769012345679)

    legacy = planet.model_dump(exclude={"equatorial_declination_deg"})
    assert type(planet).model_validate(legacy).equatorial_declination_deg is None

    for value in (None, "Unknown", float("nan"), 91):
        data["PlanetDeclination"] = value
        assert parse_planet("Sun", data).equatorial_declination_deg is None


@pytest.mark.parametrize(
    "key, headers", [("paid-key", {"x-api-key": "paid-key"}), ("FreeAPIUser", None)]
)
def test_sdk_requests_send_paid_key_as_header(monkeypatch, key, headers):
    response = Mock()
    response.json.return_value = {"Status": "Pass", "Payload": {"value": 1}}
    post = Mock(return_value=response)
    monkeypatch.setattr(client.requests, "post", post)
    monkeypatch.setattr(client.Calculate, "api_key", key)

    client.Calculate.call("AyanamsaDegree")

    assert post.call_args.kwargs.get("headers") == headers
