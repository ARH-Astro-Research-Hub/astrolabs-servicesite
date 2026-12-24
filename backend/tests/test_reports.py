import json
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import timedelta
from threading import Event
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from requests import HTTPError, Response
from sample_data import PAYLOAD
from test_birthchart import sample

from app.controllers.auth.router import require_user
from app.database import get_session
from app.main import app
from app.models.chart import ChartResponse
from app.schemas import BirthChartRequest
from app.services import reports
from app.services.birthchart import outer_planets, service

SECTION_TEXT = dict.fromkeys(reports.SECTION_PREFIXES, "A reflective theme.")


@pytest.fixture
def chart(monkeypatch):
    samples = {
        "DasaForLife": "dasha",
        "BhinnashtakavargaChart": "bav",
        "SarvashtakavargaChart": "sav",
        "AllHouseLongitudes": "house_longitudes",
        "call": "outer_ephemeris",
        "AyanamsaDegree": "ayanamsa",
    }

    def sdk_call(method, *args, **kwargs):
        if method.__name__ == "AllPlanetData":
            data = sample("planets")
            degrees = {"Sun": 185, "Mars": 35, "Venus": 8}
            data["PlanetNirayanaLongitude"]["TotalDegrees"] = degrees.get(args[0].name, 128)
            return data
        return sample(samples[method.__name__])

    monkeypatch.setattr(service, "sdk_call", sdk_call)
    monkeypatch.setattr(outer_planets, "sdk_call", sdk_call)
    data = service.calculate_birthchart(BirthChartRequest(**PAYLOAD))
    # The provider's first period starts a year after the birth instant in this fixture.
    data.calculation_metadata.birth_instant_utc -= timedelta(days=365)
    return ChartResponse(input_hash="private-hash", ayanamsa="Lahiri", data=data)


def mock_response(request):
    context = json.loads(request["input"][1]["content"])
    evidence = context["allowed_evidence_by_section"]
    body = {
        "report": SECTION_TEXT,
        "section_evidence": {section: ids[:1] for section, ids in evidence.items()},
    }
    return {
        "status": "completed",
        "model": "test-model-snapshot",
        "output": [
            {"type": "reasoning"},
            {
                "type": "message",
                "role": "assistant",
                "content": [{"type": "output_text", "text": json.dumps(body)}],
            },
        ],
    }


def test_report_and_same_document_pdf(monkeypatch, chart):
    cache = reports.ReportCache()
    monkeypatch.setattr(reports, "report_cache", cache)
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("OPENAI_MODEL", "test-model")
    now = 100.0
    monkeypatch.setattr(reports, "monotonic", lambda: now)
    profile_id, owner, other_owner = uuid4(), uuid4(), uuid4()
    active_owner = owner

    def load_profile(session, user, profile):
        if user != owner or profile != profile_id:
            raise HTTPException(404, "Profile not found")
        return SimpleNamespace(chart=chart, label="Private label")

    monkeypatch.setattr("app.controllers.reports.router.load_profile", load_profile)

    def post(url, **kwargs):
        assert url == reports.OPENAI_URL
        assert kwargs["headers"]["Authorization"] == "Bearer test-key"
        request = kwargs["json"]
        assert request["model"] == "test-model"
        assert request["store"] is False and request["max_output_tokens"] == 2400
        assert request["text"]["format"]["strict"] is True
        content = request["input"][1]["content"]
        private_values = (
            "1992-10-25", "1991-10-26", "private-hash", "Private label", str(profile_id)
        )
        for private in private_values:
            assert private not in content
        context = json.loads(content)
        facts = {item["id"]: item["detail"] for item in context["evidence"]}
        assert "1.00 to" in facts["dasha-1"]
        assert "Taurus" in facts["planet-mars"]
        assert "aspect-sun-venus-7" in facts
        assert "exchange-mars-venus" in facts
        assert facts["sav-by-sign"].endswith("Total 337.")
        return Mock(**{"json.return_value": mock_response(request)})

    provider = Mock(side_effect=post)
    monkeypatch.setattr(reports.requests, "post", provider)
    app.dependency_overrides[require_user] = lambda: active_owner
    app.dependency_overrides[get_session] = lambda: MagicMock()
    try:
        with TestClient(app) as client:
            payload = {"profile_id": str(profile_id), "report_type": "natal_overview"}
            result = client.post("/api/v1/reports", json=payload)
            assert result.status_code == 200, result.text
            document = result.json()
            assert document["report"] == SECTION_TEXT
            assert document["model"] == "test-model-snapshot"
            export = {**payload, "report_id": document["report_id"]}
            assert client.post("/api/v1/reports", json=payload).json() == document
            for request in (export, payload):
                pdf = client.post("/api/v1/reports/pdf", json=request)
                assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-")

            active_owner = other_owner
            assert client.post("/api/v1/reports/pdf", json=export).status_code == 404
            active_owner = owner
            assert client.post(
                "/api/v1/reports/pdf", json={**export, "profile_id": str(uuid4())}
            ).status_code == 404
            scope = reports.ReportScope(other_owner, profile_id, chart.input_hash, "natal_overview")
            with pytest.raises(HTTPException) as error:
                cache.find(scope, document["report_id"])
            assert error.value.status_code == 404

            now += reports.REPORT_TTL_SECONDS
            assert client.post("/api/v1/reports/pdf", json=export).status_code == 404
            monkeypatch.delenv("OPENAI_MODEL")
            assert client.post("/api/v1/reports", json=payload).status_code == 503
            provider.assert_called_once()
    finally:
        app.dependency_overrides.pop(require_user, None)
        app.dependency_overrides.pop(get_session, None)


@pytest.mark.parametrize(
    "failure,status",
    [("unknown", 502), ("unrelated", 502), ("refusal", 502), ("incomplete", 502), ("429", 503)],
)
def test_provider_failures_are_sanitized(monkeypatch, chart, failure, status):
    def post(url, **kwargs):
        data = mock_response(kwargs["json"])
        part = data["output"][1]["content"][0]
        if failure in {"unknown", "unrelated"}:
            document = json.loads(part["text"])
            document["section_evidence"]["chart_overview"] = [
                "secret-id" if failure == "unknown" else "sav-by-sign"
            ]
            part["text"] = json.dumps(document)
        elif failure == "refusal":
            part.update(type="refusal", refusal="secret refusal")
        elif failure == "incomplete":
            data["status"] = "incomplete"
        else:
            response = Response()
            response.status_code = 429
            raise HTTPError("secret quota message", response=response)
        return Mock(**{"json.return_value": data})

    monkeypatch.setattr(reports.requests, "post", post)
    with pytest.raises(HTTPException) as error:
        reports._generate("test-key", "test-model", reports.build_evidence(chart))
    assert error.value.status_code == status and "secret" not in error.value.detail


def test_concurrent_generation_and_owner_limit(monkeypatch, chart):
    waiting = Event()

    class WaitingFuture(Future):
        def result(self, timeout=None):
            waiting.set()
            return super().result(timeout)

    def post(url, **kwargs):
        assert waiting.wait(2)
        return Mock(**{"json.return_value": mock_response(kwargs["json"])})

    provider = Mock(side_effect=post)
    monkeypatch.setattr(reports, "Future", WaitingFuture)
    monkeypatch.setattr(reports.requests, "post", provider)
    monkeypatch.setattr(reports, "MAX_OWNER_GENERATIONS", 1)
    cache = reports.ReportCache()
    scope = reports.ReportScope(uuid4(), uuid4(), chart.input_hash, "natal_overview")
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [
            pool.submit(cache.get_or_create, scope, chart, "test-model", "test-key")
            for _ in range(2)
        ]
        assert jobs[0].result(timeout=5).report_id == jobs[1].result(timeout=5).report_id
    another_profile = reports.ReportScope(
        scope.owner, uuid4(), chart.input_hash, "natal_overview"
    )
    with pytest.raises(HTTPException) as error:
        cache.get_or_create(another_profile, chart, "test-model", "test-key")
    assert error.value.status_code == 429
    provider.assert_called_once()
