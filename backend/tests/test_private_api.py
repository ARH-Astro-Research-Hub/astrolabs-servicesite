from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app.database import get_session
from app.main import app


@pytest.mark.parametrize(
    "path",
    ["birthchart", "dasha", "ashtakavarga", "ashtakavarga/Sun"],
)
def test_astrology_routes_require_sign_in(path):
    app.dependency_overrides[get_session] = lambda: Mock()
    try:
        with TestClient(app) as client:
            response = client.post(f"/api/v1/astrology/{path}", json={})
    finally:
        app.dependency_overrides.pop(get_session)
    assert response.status_code == 401
