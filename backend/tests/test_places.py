from unittest.mock import Mock, patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.controllers.auth.router import require_user
from app.main import app


@pytest.fixture
def client():
    app.dependency_overrides[require_user] = uuid4
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.pop(require_user)


@pytest.mark.parametrize(
    ("day", "time", "expected"),
    [
        ("1992-01-10", "12:00", ["-06:00"]),
        ("1992-07-10", "12:00", ["-05:00"]),
        ("2020-11-01", "01:30", ["-05:00", "-06:00"]),
        ("2020-03-08", "02:30", None),
    ],
)
def test_offset_uses_birth_date_and_handles_clock_changes(client, day, time, expected):
    response = client.post(
        "/api/v1/places/offset",
        json={
            "birth_date": day,
            "birth_time": time,
            "timezone": "America/Chicago",
        },
    )
    if expected is None:
        assert response.status_code == 422 and "skipped" in response.json()["detail"]
    else:
        assert response.status_code == 200 and response.json() == expected


def test_place_search_returns_coordinates_and_zone(client):
    place = {
        "id": 4887398,
        "name": "Chicago",
        "admin1": "Illinois",
        "country": "United States",
        "latitude": 41.85003,
        "longitude": -87.65005,
        "timezone": "America/Chicago",
    }
    with patch("app.controllers.places.router.requests.get") as get:
        get.return_value = Mock()
        get.return_value.json.return_value = {"results": [place]}
        response = client.get("/api/v1/places", params={"query": "Chicago"})
        assert response.status_code == 200 and response.json() == [place]
        assert get.call_args.kwargs["params"]["name"] == "Chicago"
