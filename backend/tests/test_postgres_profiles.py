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
    monkeypatch.setenv("REPORT_PROVIDER", "grok")
    monkeypatch.setenv("XAI_API_KEY", "test-key")
    monkeypatch.setenv("GROQ_API_KEY", "test-groq-key")
    monkeypatch.delenv("GROQ_MODEL", raising=False)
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
        if method in {"responses", "completions"}:
            request = kwargs["json"]
            if method == "responses":
                assert request["store"] is False
                payload = request["input"][1]["content"]
            else:
                assert url == "https://api.groq.com/openai/v1/chat/completions"
                assert kwargs["headers"]["Authorization"] == "Bearer test-groq-key"
                assert request["model"] == "openai/gpt-oss-120b"
                schema = request["response_format"]["json_schema"]
                assert schema["strict"] is True
                assert set(schema["schema"]["required"]) == set(report_fields)
                payload = request["messages"][1]["content"]
            context = json.loads(payload)
            assert set(context) == {
                "ayanamsa",
                "lagna",
                "planets",
                "houses",
                "dasha_tree",
                "bav",
                "sav",
            }
            assert "1992-10-25" not in payload
            assert "Private label" not in payload
            if method == "completions":
                response.json.return_value = {
                    "model": "openai/gpt-oss-120b",
                    "choices": [
                        {
                            "finish_reason": "stop",
                            "message": {"content": json.dumps(report_fields)},
                        }
                    ],
                }
                return response
            response.json.return_value = {
                "status": "completed",
                "output": [
                    {
                        "type": "message",
                        "role": "assistant",
                        "content": [
                            {"type": "output_text", "text": json.dumps(report_fields)}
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
                assert len(client.get("/api/v1/profiles").json()) == 11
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
                pdf = client.post("/api/v1/reports/pdf", json=request)
                assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-")
                assert pdf.headers["content-type"] == "application/pdf"
                assert "attachment" in pdf.headers["content-disposition"]
                monkeypatch.setenv("REPORT_PROVIDER", "groq")
                groq_report = client.post("/api/v1/reports", json=request)
                assert groq_report.status_code == 200, groq_report.text
                assert groq_report.json()["model"] == "openai/gpt-oss-120b"
                assert groq_report.json()["report"] == report_fields
                groq_pdf = client.post("/api/v1/reports/pdf", json=request)
                assert groq_pdf.status_code == 200 and groq_pdf.content.startswith(
                    b"%PDF-"
                )
                assert calls[15:] == [
                    "responses",
                    "responses",
                    "completions",
                    "completions",
                ]
        finally:
            app.dependency_overrides.pop(get_session, None)
            transaction.rollback()
