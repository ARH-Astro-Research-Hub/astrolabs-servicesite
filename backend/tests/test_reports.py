import json
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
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
from app.services.dossier import build_chart_dossier, dossier_facts


@pytest.fixture
def chart(monkeypatch):
    responses = {
        "AllPlanetLongitude": "all_planet_longitude",
        "AllHouseLongitudes": "house_longitudes",
        "DasaForLife": "dasha",
        "BhinnashtakavargaChart": "bav",
        "call": "outer_ephemeris",
        "AyanamsaDegree": "ayanamsa",
    }

    def sdk_call(method, *args, **kwargs):
        return sample(responses[method.__name__])

    monkeypatch.setattr(service, "sdk_call", sdk_call)
    monkeypatch.setattr(outer_planets, "sdk_call", sdk_call)
    data = service.calculate_birthchart(BirthChartRequest(**PAYLOAD))
    return ChartResponse(input_hash="private-hash", ayanamsa="Lahiri", data=data)


def findings(receipt):
    def finding(title):
        return {"title": title, "verdict": "You steady the room.", "receipts": [receipt]}

    past = {"period": "Early 2023 to early 2025", **finding("A stretched season")}
    return {
        "headline": "A steady builder",
        "core_tension": finding("Pace <and> patience"),
        "strengths": [finding("Focus"), finding("Care")],
        "blind_spots": [finding("Haste"), finding("Doubt")],
        "past_validations": [past, past],
        "present_chapter": finding("Right now"),
    }


def openai_reply(request, receipt=None):
    facts = dossier_facts(request["input"][1]["content"])
    body = findings(receipt or facts[0])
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


class FakeRepository:
    """Stands in for app.repositories.reports."""

    def __init__(self):
        self.rows = []
        self.saved_ratings = {}

    def ratings(self, session, report_id):
        return {key[1]: value for key, value in self.saved_ratings.items() if key[0] == report_id}

    def save_rating(self, session, report_id, checkpoint, rating):
        self.saved_ratings[report_id, checkpoint] = rating

    def latest(self, session, profile_id, report_type, input_hash, version):
        matches = [
            row for row in self.rows
            if (row.profile_id, row.report_type, row.input_hash, row.version)
            == (profile_id, report_type, input_hash, version)
        ]
        return matches[-1] if matches else None

    def by_id(self, session, report_id, *identity):
        row = self.latest(session, *identity)
        return next((r for r in self.rows if row and r.id == report_id), None)

    def add(self, session, **values):
        row = SimpleNamespace(id=uuid4(), created_at=datetime.now(timezone.utc), **values)
        self.rows.append(row)
        return row


@pytest.fixture
def store(monkeypatch):
    repository = FakeRepository()
    monkeypatch.setattr(reports, "report_repository", repository)
    monkeypatch.setattr(reports, "report_generator", reports.ReportGenerator())
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("OPENAI_MODEL", "test-model")
    return repository


def mock_openai(monkeypatch, reply=openai_reply):
    provider = Mock(
        side_effect=lambda url, **kwargs: Mock(**{"json.return_value": reply(kwargs["json"])})
    )
    monkeypatch.setattr(reports.requests, "post", provider)
    return provider


def test_report_is_saved_private_and_downloadable(monkeypatch, chart, store):
    profile_id, owner = uuid4(), uuid4()
    active_owner = owner

    def load_profile(session, user, profile):
        if user != owner or profile != profile_id:
            raise HTTPException(404, "Profile not found.")
        return SimpleNamespace(chart=chart, label="Private label")

    monkeypatch.setattr("app.controllers.reports.router.load_profile", load_profile)
    provider = mock_openai(monkeypatch)
    app.dependency_overrides[require_user] = lambda: active_owner
    app.dependency_overrides[get_session] = lambda: MagicMock()
    try:
        with TestClient(app) as client:
            payload = {"profile_id": str(profile_id), "report_type": "natal_overview"}
            result = client.post("/api/v1/reports", json=payload)
            assert result.status_code == 200, result.text
            document = result.json()

            request = provider.call_args.kwargs["json"]
            assert request["store"] is False
            content = request["input"][1]["content"]
            for private in ("1992", "private-hash", "Private label", str(profile_id)):
                assert private not in content
            definitions = request["text"]["format"]["schema"]["$defs"]
            for name in ("Finding", "PastValidation"):
                allowed = definitions[name]["properties"]["receipts"]["items"]["enum"]
                assert allowed == dossier_facts(content)

            # A restart loses the generator's memory but not the report.
            monkeypatch.setattr(reports, "report_generator", reports.ReportGenerator())
            monkeypatch.delenv("OPENAI_API_KEY")
            assert client.post("/api/v1/reports", json=payload).json() == document
            export = {**payload, "report_id": document["report_id"]}
            for body in (export, payload):
                pdf = client.post("/api/v1/reports/pdf", json=body)
                assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-")
            for unknown in (str(uuid4()), "not-an-id"):
                missing = client.post(
                    "/api/v1/reports/pdf", json={**payload, "report_id": unknown}
                )
                assert missing.status_code == 404

            rating = {**export, "checkpoint": 1, "rating": "partially"}
            assert client.post("/api/v1/reports/feedback", json=rating).status_code == 204
            rating["rating"] = "spot_on"
            assert client.post("/api/v1/reports/feedback", json=rating).status_code == 204
            reloaded = client.post("/api/v1/reports", json=payload).json()
            assert reloaded["feedback"] == {"1": "spot_on"}
            for bad, status in (
                ({"checkpoint": 2}, 422),
                ({"checkpoint": 3}, 422),
                ({"rating": "maybe"}, 422),
                ({"report_id": str(uuid4())}, 404),
            ):
                response = client.post("/api/v1/reports/feedback", json={**rating, **bad})
                assert response.status_code == status, bad

            active_owner = uuid4()
            assert client.post("/api/v1/reports/feedback", json=rating).status_code == 404
            assert client.post("/api/v1/reports", json=payload).status_code == 404
            assert client.post("/api/v1/reports/pdf", json=export).status_code == 404
            provider.assert_called_once()
    finally:
        app.dependency_overrides.pop(require_user, None)
        app.dependency_overrides.pop(get_session, None)


def test_report_is_replaced_when_the_antardasha_changes(monkeypatch, chart, store):
    provider = mock_openai(monkeypatch)
    owner, profile_id = uuid4(), uuid4()
    arguments = (MagicMock(), owner, profile_id, "natal_overview", chart)
    first = reports.get_report(*arguments)
    # Written during an earlier Antardasha.
    store.rows[0].created_at -= timedelta(days=365 * 8)
    second = reports.get_report(*arguments)
    assert second.report_id != first.report_id
    assert provider.call_count == 2
    # The earlier report can still be downloaded.
    assert reports.get_report(*arguments, first.report_id).report_id == first.report_id


@pytest.mark.parametrize(
    "failure,status",
    [("invented", 502), ("refusal", 502), ("incomplete", 502), ("429", 503)],
)
def test_provider_failures_are_logged_and_sanitized(monkeypatch, chart, caplog, failure, status):
    def post(url, **kwargs):
        if failure == "429":
            response = Response()
            response.status_code = 429
            raise HTTPError("secret quota message", response=response)
        data = openai_reply(kwargs["json"], "secret claim" if failure == "invented" else None)
        if failure == "refusal":
            data["output"][1]["content"][0].update(type="refusal", refusal="secret refusal")
        elif failure == "incomplete":
            data["status"] = "incomplete"
        return Mock(**{"json.return_value": data})

    monkeypatch.setattr(reports.requests, "post", post)
    with pytest.raises(HTTPException) as error:
        reports._generate("test-key", "test-model", build_chart_dossier(chart.data))
    assert error.value.status_code == status and "secret" not in error.value.detail
    assert "Report generation failed" in caplog.text and "secret" not in caplog.text


def test_schema_has_nothing_beside_a_ref():
    """OpenAI's strict mode answers HTTP 400 to any keyword next to "$ref"."""

    def nodes(value):
        if isinstance(value, dict):
            yield value
            value = list(value.values())
        if isinstance(value, list):
            for item in value:
                yield from nodes(item)

    references = [node for node in nodes(reports._schema(["fact"])) if "$ref" in node]
    assert references and all(list(node) == ["$ref"] for node in references)


def test_rejected_request_logs_the_error_code_but_not_the_message(monkeypatch, chart, caplog):
    def post(url, **kwargs):
        response = Response()
        response.status_code = 400
        response._content = json.dumps({"error": {
            "message": "secret echo", "code": "invalid_json_schema", "param": "text.format.schema",
        }}).encode()
        raise HTTPError("secret echo", response=response)

    monkeypatch.setattr(reports.requests, "post", post)
    with pytest.raises(HTTPException) as error:
        reports._generate("test-key", "test-model", build_chart_dossier(chart.data))
    assert error.value.status_code == 502
    assert "HTTP 400 code=invalid_json_schema param=text.format.schema" in caplog.text
    assert "secret" not in caplog.text


def test_concurrent_requests_share_one_generation_and_the_owner_limit(monkeypatch):
    waiting = Event()

    class WaitingFuture(Future):
        def result(self, timeout=None):
            waiting.set()
            return super().result(timeout)

    def produce():
        assert waiting.wait(2)
        return "report"

    producer = Mock(side_effect=produce)
    monkeypatch.setattr(reports, "Future", WaitingFuture)
    monkeypatch.setattr(reports, "MAX_OWNER_GENERATIONS", 1)
    generator = reports.ReportGenerator()
    owner = uuid4()
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [
            pool.submit(generator.run, ("same",), owner, lambda: None, producer)
            for _ in range(2)
        ]
        assert [job.result(timeout=5) for job in jobs] == ["report", "report"]
    # A saved report costs nothing, even once the limit is reached.
    assert generator.run(("saved",), owner, lambda: "saved", producer) == "saved"
    with pytest.raises(HTTPException) as error:
        generator.run(("another",), owner, lambda: None, producer)
    assert error.value.status_code == 429
    producer.assert_called_once()


def with_headline(data, headline):
    part = data["output"][1]["content"][0]
    part["text"] = json.dumps({**json.loads(part["text"]), "headline": headline})
    return data


@pytest.mark.parametrize(
    "prose",
    ["Saturn tests you", "Your Antardasha shift", "Pressure in H12", "The 12th house", "SAV 20",
     "A Pisces season"],
)
def test_jargon_is_detected_only_in_prose(prose):
    body = findings("Saturn | Pisces CURRENT | H12 from Lagna | SAV: 20")
    assert reports.jargon_in(reports.PersonCentricFindings(**body)) == []
    body["present_chapter"]["verdict"] = prose
    assert reports.jargon_in(reports.PersonCentricFindings(**body))


def test_ordinary_english_is_not_jargon():
    body = findings("fact")
    body["headline"] = "You would rather build a house under the sun than march to the moon"
    assert reports.jargon_in(reports.PersonCentricFindings(**body)) == []


def test_jargon_gets_one_rewrite_then_fails(monkeypatch, chart):
    replies = []

    def reply(request):
        data = openai_reply(request)
        replies.append(request)
        return with_headline(data, "Saturn rules you") if len(replies) == 1 else data

    mock_openai(monkeypatch, reply)
    dossier = build_chart_dossier(chart.data)
    _, document = reports._generate("test-key", "test-model", dossier)
    assert document.headline == "A steady builder"
    assert len(replies) == 2 and "Saturn" in replies[1]["input"][-1]["content"]

    provider = mock_openai(
        monkeypatch, lambda request: with_headline(openai_reply(request), "Saturn rules you")
    )
    with pytest.raises(HTTPException) as error:
        reports._generate("test-key", "test-model", dossier)
    assert error.value.status_code == 502
    assert provider.call_count == 2
