"""Run against a development database with ASTROLABS_TEST_POSTGRES=1."""

import json
import os
from unittest.mock import Mock, patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sample_data import PAYLOAD
from sqlalchemy.orm import Session
from test_birthchart import sample

from app.controllers.auth.router import require_user
from app.database import get_engine, get_session
from app.main import app

pytestmark = pytest.mark.skipif(
    os.getenv("ASTROLABS_TEST_POSTGRES") != "1",
    reason="Requires an initialized development PostgreSQL database",
)


def test_dasha_profiles_and_reports_share_calculation(monkeypatch):
    credentials = {
        "email": f"{uuid4()}@example.com",
        "password": "a test password for ASTRA",
    }
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("OPENAI_MODEL", "test-model")
    monkeypatch.setenv("VEDASTRO_MIN_INTERVAL_SECONDS", "0")
    birth = {**PAYLOAD, "birth_date": "1992-10-26"}
    responses = {
        "AllPlanetData": "planets",
        "AllHouseLongitudes": "house_longitudes",
        "DasaForLife": "dasha",
        "BhinnashtakavargaChart": "bav",
        "SarvashtakavargaChart": "sav",
        "EphemerisPositions": "outer_ephemeris",
        "AyanamsaDegree": "ayanamsa",
    }
    report_fields = dict.fromkeys(
        ("chart_overview", "planetary_themes", "dasha_themes", "ashtakavarga_themes"),
        "Example interpretation",
    )
    calls = []

    def provider(url, **kwargs):
        method = url.rsplit("/", 1)[-1]
        calls.append(method)
        response = Mock()
        if method == "responses":
            assert url == "https://api.openai.com/v1/responses"
            request = kwargs["json"]
            assert request["store"] is False
            assert request["model"] == "test-model"
            assert request["text"]["format"]["strict"] is True
            payload = request["input"][1]["content"]
            assert "1992-10-25" not in payload
            assert "1992-10-26" not in payload
            assert "Private label" not in payload
            context = json.loads(payload)
            document = {
                "report": report_fields,
                "section_evidence": {
                    section: ids[:1]
                    for section, ids in context["allowed_evidence_by_section"].items()
                },
            }
            response.json.return_value = {
                "status": "completed",
                "output": [
                    {
                        "type": "message",
                        "role": "assistant",
                        "content": [
                            {"type": "output_text", "text": json.dumps(document)}
                        ],
                    }
                ],
            }
        else:
            response.json.return_value = {
                "Status": "Pass",
                "Payload": {method: sample(responses[method])},
            }
        return response

    with get_engine().connect() as connection:
        transaction = connection.begin()

        def test_session():
            with Session(
                bind=connection, join_transaction_mode="create_savepoint"
            ) as session:
                yield session

        app.dependency_overrides[get_session] = test_session
        app.dependency_overrides[require_user] = uuid4
        try:
            with (
                TestClient(app, base_url="https://testserver") as client,
                patch("requests.post", side_effect=provider),
            ):
                dasha = client.post("/api/v1/astrology/dasha", json=birth)
                assert dasha.status_code == 200, dasha.text
                assert (
                    client.post("/api/v1/astrology/dasha", json=birth).json()
                    == dasha.json()
                )
                ashta = client.post("/api/v1/astrology/ashtakavarga", json=birth)
                assert ashta.status_code == 200, ashta.text
                assert calls == [
                    "DasaForLife",
                    "BhinnashtakavargaChart",
                    "SarvashtakavargaChart",
                ]

                app.dependency_overrides.pop(require_user)
                assert client.get("/api/v1/profiles").status_code == 401
                register = client.post("/api/v1/auth/register", json=credentials)
                assert register.status_code == 201, register.text
                assert "HttpOnly" in register.headers["set-cookie"]
                assert (
                    client.post("/api/v1/auth/register", json=credentials).status_code
                    == 409
                )
                for number in range(11):
                    profile = client.post(
                        "/api/v1/profiles",
                        json={"label": f"Private label {number}", "birth": birth},
                    )
                    assert profile.status_code == 201, profile.text
                profile_id = profile.json()["profile_id"]
                assert len(calls) == 15
                duplicate = client.post(
                    "/api/v1/profiles",
                    json={"label": "Private label 10", "birth": birth},
                )
                assert duplicate.status_code == 409
                listed = client.get("/api/v1/profiles").json()
                assert len(listed) == 11
                assert listed[0]["birth_date"] == birth["birth_date"]
                assert listed[0]["birth_time"] == birth["birth_time"]
                assert listed[0]["birth_place"] == birth.get(
                    "location_name", "Birth location"
                )
                saved = client.get(f"/api/v1/profiles/{profile_id}").json()["chart"]
                assert (
                    saved["input_hash"]
                    == dasha.json()["input_hash"]
                    == ashta.json()["input_hash"]
                )
                assert saved["data"]["dasha_tree"] == dasha.json()["dasha_tree"]

                request = {"profile_id": profile_id, "report_type": "natal_overview"}
                assert client.post("/api/v1/auth/logout").status_code == 204
                assert client.get("/api/v1/profiles").status_code == 401
                other = {**credentials, "email": f"{uuid4()}@example.com"}
                assert (
                    client.post("/api/v1/auth/register", json=other).status_code == 201
                )
                assert client.get("/api/v1/profiles").json() == []
                assert client.get(f"/api/v1/profiles/{profile_id}").status_code == 404
                assert client.post("/api/v1/reports", json=request).status_code == 404
                assert len(calls) == 15

                assert (
                    client.post("/api/v1/reports/pdf", json=request).status_code == 404
                )
                assert client.post("/api/v1/auth/logout").status_code == 204
                assert (
                    client.post(
                        "/api/v1/auth/login", json={**credentials, "password": "wrong"}
                    ).status_code
                    == 401
                )
                assert (
                    client.post("/api/v1/auth/login", json=credentials).status_code
                    == 200
                )
                report = client.post("/api/v1/reports", json=request)
                assert report.status_code == 200, report.text
                assert report.json()["report"] == report_fields
                report_id = report.json()["report_id"]
                pdf = client.post(
                    "/api/v1/reports/pdf", json={**request, "report_id": report_id}
                )
                assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-")
                assert pdf.headers["content-type"] == "application/pdf"
                assert "attachment" in pdf.headers["content-disposition"]
                assert client.post("/api/v1/reports/pdf", json=request).status_code == 200
                assert calls[15:] == ["responses"]
        finally:
            app.dependency_overrides.pop(get_session, None)
            app.dependency_overrides.pop(require_user, None)
            transaction.rollback()
