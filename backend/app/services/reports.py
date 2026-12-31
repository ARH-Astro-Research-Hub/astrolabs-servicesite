import logging
import os
import re
from collections import deque
from concurrent.futures import Future, TimeoutError as FutureTimeout
from datetime import datetime, time, timezone
from pathlib import Path
from threading import Lock
from time import monotonic
from uuid import UUID

import requests
from fastapi import HTTPException

from app.astro_core.longitude import NAKSHATRAS, SIGNS
from app.models.chart import ChartResponse
from app.models.person_centric_findings import PersonCentricFindings
from app.models.report import Rating, ReportResponse, ReportType
from app.repositories import reports as report_repository
from app.services.dossier import build_chart_dossier, dossier_facts

logger = logging.getLogger(__name__)

OPENAI_URL = "https://api.openai.com/v1/responses"
OPENAI_TIMEOUT = (5, 60)
MAX_OUTPUT_TOKENS = 3000
DEFAULT_REPORT_MODEL = "gpt-6.1-terra"
REPORT_VERSION = 4
# One rewrite if technical words reach the readable prose.
PROSE_ATTEMPTS = 2
MAX_IN_FLIGHT = 4
RATE_WINDOW_SECONDS = 60 * 60
MAX_OWNER_GENERATIONS = 4
MAX_GLOBAL_GENERATIONS = 24

PLAYBOOK = (Path(__file__).resolve().parents[1] / "prompts" / "playbook_v1.md").read_text(
    encoding="utf-8"
)


def _schema(facts: list[str]) -> dict:
    """Restrict every receipt to a line of the dossier, so evidence cannot be invented."""
    schema = PersonCentricFindings.model_json_schema()
    for definition in schema["$defs"].values():
        receipts = definition["properties"].get("receipts")
        if receipts:
            receipts["items"] = {"type": "string", "enum": facts}
    return schema


# Names are matched with their capitals, so "under the sun" stays ordinary English.
_NAMES = (
    "Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu",
    "Uranus", "Neptune", "Pluto", "SAV", "BAV", *SIGNS, *NAKSHATRAS,
)
_HOUSE = (
    r"first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|twelfth|"
    r"(?:1[0-2]|[1-9])(?:st|nd|rd|th)"
)
_TERMS = (
    r"(?:maha|antar|pratyantar)?dashas?|nakshatras?|lagna|ascendant|ashtakavarga|bindus?|"
    r"retrograde|transit(?:s|ing|ed)?|H(?:1[0-2]|[1-9])|house (?:1[0-2]|[1-9])|"
    rf"(?:{_HOUSE})[- ]house"
)
JARGON = (
    re.compile(rf"\b(?:{'|'.join(map(re.escape, _NAMES))})\b"),
    re.compile(rf"\b(?:{_TERMS})\b", re.IGNORECASE),
)


def jargon_in(document: PersonCentricFindings) -> list[str]:
    """Technical words found in the prose; receipts are where they belong."""

    def prose(value):
        if isinstance(value, str):
            yield value
        elif isinstance(value, list):
            for item in value:
                yield from prose(item)
        elif isinstance(value, dict):
            for key, item in value.items():
                if key != "receipts":
                    yield from prose(item)

    text = "\n".join(prose(document.model_dump()))
    return sorted({match.group() for pattern in JARGON for match in pattern.finditer(text)})


def cited_receipts(document: PersonCentricFindings) -> list[str]:
    sections = [
        document.core_tension,
        *document.strengths,
        *document.blind_spots,
        *document.past_validations,
        document.present_chapter,
    ]
    return [receipt for section in sections for receipt in section.receipts]


def _failure(status: int, detail: str, reason: str) -> HTTPException:
    logger.error("Report generation failed: %s", reason)
    return HTTPException(status, detail)


def _error_code(response) -> str:
    """OpenAI's short error identifiers. Its message is not logged, as it can quote input."""
    try:
        error = response.json()["error"]
        return "".join(f" {name}={str(error[name])[:80]}" for name in ("code", "param") if error.get(name))
    except (AttributeError, KeyError, TypeError, ValueError):
        return ""


def _generate(key: str, model: str, dossier: str) -> tuple[str, PersonCentricFindings]:
    facts = dossier_facts(dossier)
    payload = {
        "model": model,
        "store": False,
        "max_output_tokens": MAX_OUTPUT_TOKENS,
        "input": [
            {"role": "system", "content": PLAYBOOK},
            {"role": "user", "content": dossier},
        ],
        "text": {
            "format": {
                "type": "json_schema",
                "name": "PersonCentricFindings",
                "strict": True,
                "schema": _schema(facts),
            }
        },
    }
    if model == DEFAULT_REPORT_MODEL or model.startswith(f"{DEFAULT_REPORT_MODEL}-"):
        payload["reasoning"] = {"effort": "low"}
    try:
        for _ in range(PROSE_ATTEMPTS):
            response = requests.post(
                OPENAI_URL,
                headers={"Authorization": f"Bearer {key}"},
                json=payload,
                timeout=OPENAI_TIMEOUT,
                allow_redirects=False,
            )
            response.raise_for_status()
            data = response.json()
            if data["status"] != "completed":
                raise _failure(502, "OpenAI returned an incomplete report.", "incomplete response")
            content = []
            for item in data["output"]:
                if item["type"] != "message" or item.get("role") != "assistant":
                    continue
                for part in item["content"]:
                    if part["type"] == "refusal":
                        raise _failure(502, "OpenAI declined to generate the report.", "refusal")
                    if part["type"] == "output_text":
                        content.append(part["text"])
            draft = "".join(content)
            document = PersonCentricFindings.model_validate_json(draft)
            if not set(cited_receipts(document)) <= set(facts):
                raise _failure(
                    502, "OpenAI did not return a valid grounded report.", "unknown evidence cited"
                )
            words = jargon_in(document)
            if not words:
                resolved_model = data.get("model")
                if not isinstance(resolved_model, str) or not resolved_model:
                    resolved_model = model
                return resolved_model, document
            logger.warning("Report prose used technical words: %s", ", ".join(words))
            payload = {
                **payload,
                "input": [
                    *payload["input"][:2],
                    {"role": "assistant", "content": draft},
                    {
                        "role": "user",
                        "content": "Rewrite the report in plain English. These technical words "
                        f"must not appear outside receipts: {', '.join(words)}.",
                    },
                ],
            }
        raise _failure(502, "The report could not be written in plain English.", "jargon")
    except requests.Timeout:
        raise _failure(504, "OpenAI timed out.", "timeout") from None
    except requests.HTTPError as exc:
        status = exc.response.status_code if exc.response is not None else None
        if status == 429:
            raise _failure(
                503, "OpenAI is temporarily unavailable for reports.", "HTTP 429"
            ) from None
        raise _failure(
            502, "OpenAI could not generate the report.", f"HTTP {status}{_error_code(exc.response)}"
        ) from None
    except (requests.RequestException, KeyError, TypeError, ValueError, AttributeError) as exc:
        # The exception text can quote the report, so only its type is logged.
        raise _failure(
            502, "OpenAI did not return a valid grounded report.", type(exc).__name__
        ) from None


class ReportGenerator:
    """Limits paid generations and joins concurrent requests for the same report."""

    def __init__(self):
        self._lock = Lock()
        self._pending: dict[tuple, Future[ReportResponse]] = {}
        self._attempts: deque[tuple[float, UUID]] = deque()

    def run(self, key: tuple, owner: UUID, saved, produce) -> ReportResponse:
        with self._lock:
            now = monotonic()
            while self._attempts and self._attempts[0][0] <= now - RATE_WINDOW_SECONDS:
                self._attempts.popleft()
            pending = self._pending.get(key)
            if pending is None:
                if len(self._pending) >= MAX_IN_FLIGHT:
                    raise HTTPException(503, "Report generation is busy. Try again later.")
                job = Future()
                self._pending[key] = job

        if pending is not None:
            try:
                return pending.result(timeout=PROSE_ATTEMPTS * sum(OPENAI_TIMEOUT) + 5)
            except FutureTimeout:
                raise HTTPException(504, "Report generation timed out.") from None

        try:
            # Another request may have saved the report since the caller looked.
            response = saved()
            if response is None:
                self._count(owner)
                response = produce()
        except BaseException as exc:
            with self._lock:
                del self._pending[key]
            job.set_exception(exc)
            raise

        with self._lock:
            del self._pending[key]
        job.set_result(response)
        return response

    def _count(self, owner: UUID):
        with self._lock:
            owner_attempts = sum(attempt == owner for _, attempt in self._attempts)
            if (
                len(self._attempts) >= MAX_GLOBAL_GENERATIONS
                or owner_attempts >= MAX_OWNER_GENERATIONS
            ):
                raise HTTPException(429, "Report generation limit reached. Try again later.")
            self._attempts.append((monotonic(), owner))


report_generator = ReportGenerator()


def _antardasha(chart: ChartResponse, moment: datetime) -> datetime | None:
    """Start of the Antardasha running on a day, as the dossier evaluates it."""
    instant = datetime.combine(moment.astimezone(timezone.utc).date(), time.min, timezone.utc)
    return next(
        (
            sub.start
            for period in chart.data.dasha_tree
            for sub in period.sub_periods
            if sub.start <= instant < sub.end
        ),
        None,
    )


def _response(row, feedback: dict[int, str] | None = None) -> ReportResponse:
    return ReportResponse(
        feedback=feedback or {},
        profile_id=row.profile_id,
        report_type=row.report_type,
        model=row.model,
        report_id=str(row.id),
        created_at=row.created_at,
        report=row.document,
    )


def get_report(
    session,
    owner: UUID,
    profile_id: UUID,
    report_type: ReportType,
    chart: ChartResponse,
    report_id: str | None = None,
) -> ReportResponse:
    """The caller must have checked that the profile belongs to the owner."""
    identity = (profile_id, report_type, chart.input_hash, REPORT_VERSION)

    if report_id is not None:
        try:
            wanted = UUID(report_id)
        except ValueError:
            wanted = None
        with session.begin():
            row = wanted and report_repository.by_id(session, wanted, *identity)
            if row:
                return _response(row, report_repository.ratings(session, row.id))
        raise HTTPException(404, "This report is unavailable. Generate a new report.")

    def saved() -> ReportResponse | None:
        with session.begin():
            row = report_repository.latest(session, *identity)
            # A report describes "now", so it is replaced once the Antardasha changes.
            if row and _antardasha(chart, row.created_at) == _antardasha(
                chart, datetime.now(timezone.utc)
            ):
                return _response(row, report_repository.ratings(session, row.id))
        return None

    if document := saved():
        return document
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    model = os.environ.get("OPENAI_MODEL", "").strip() or DEFAULT_REPORT_MODEL
    if not api_key:
        raise HTTPException(503, "Reporting requires OPENAI_API_KEY.")

    def produce() -> ReportResponse:
        resolved_model, findings = _generate(api_key, model, build_chart_dossier(chart.data))
        with session.begin():
            row = report_repository.add(
                session,
                profile_id=profile_id,
                report_type=report_type,
                input_hash=chart.input_hash,
                version=REPORT_VERSION,
                model=resolved_model[:128],
                document=findings.model_dump(),
            )
            return _response(row)

    return report_generator.run(identity, owner, saved, produce)


def rate_checkpoint(
    session,
    profile_id: UUID,
    report_type: ReportType,
    chart: ChartResponse,
    report_id: UUID,
    checkpoint: int,
    rating: Rating,
) -> None:
    """The caller must have checked that the profile belongs to the owner."""
    with session.begin():
        row = report_repository.by_id(
            session, report_id, profile_id, report_type, chart.input_hash, REPORT_VERSION
        )
        if row is None:
            raise HTTPException(404, "This report is unavailable. Generate a new report.")
        if checkpoint >= len(row.document["past_validations"]):
            raise HTTPException(422, "This report has no such checkpoint.")
        report_repository.save_rating(session, row.id, checkpoint, rating)
