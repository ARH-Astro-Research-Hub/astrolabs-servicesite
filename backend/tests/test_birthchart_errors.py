from unittest.mock import Mock, patch

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from requests.exceptions import ConnectionError, HTTPError, Timeout

from app.main import app

client = TestClient(app)
from sample_data import PAYLOAD

from app.controllers.auth.router import require_user
from app.database import get_session
from app.services.birthchart.service import calculate_birthchart

ENDPOINT = "/api/v1/astrology/birthchart"


@pytest.fixture(autouse=True)
def bypass_cache():
    app.dependency_overrides[get_session] = lambda: Mock()
    app.dependency_overrides[require_user] = uuid4
    try:
        with patch(
            "app.controllers.birthchart.router.get_cached_chart",
            side_effect=lambda session, birth, ayanamsa: (
                "test",
                calculate_birthchart(birth),
            ),
        ):
            yield
    finally:
        app.dependency_overrides.clear()


@pytest.mark.parametrize(
    "field,value",
    [
        ("birth_date", "1992-02-30"),
        ("birth_time", "24:00"),
        ("timezone_offset", "+14:30"),
        ("timezone_offset", "05:30"),
        ("latitude", 91),
        ("longitude", -181),
    ],
)
def test_invalid_input_never_calls_provider(field, value):
    with patch("vedastro.calculate.requests.post") as post:
        response = client.post(ENDPOINT, json={**PAYLOAD, field: value})
    assert response.status_code == 422
    post.assert_not_called()


@pytest.mark.parametrize(
    "error,status",
    [
        (Timeout("secret"), 504),
        (ConnectionError("secret"), 502),
        (HTTPError("secret"), 502),
    ],
)
def test_provider_errors_are_sanitized(error, status):
    with patch("vedastro.calculate.requests.post", side_effect=error):
        response = client.post(ENDPOINT, json=PAYLOAD)
    assert response.status_code == status
    assert "secret" not in response.text


def test_invalid_provider_result():
    response = Mock()
    response.json.return_value = {
        "Status": "Pass",
        "Payload": {"Name": "Unknown", "Other": 1},
    }
    with patch("vedastro.calculate.requests.post", return_value=response):
        result = client.post(ENDPOINT, json=PAYLOAD)
    assert result.status_code == 502
