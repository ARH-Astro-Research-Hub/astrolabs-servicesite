import os
from collections import OrderedDict, deque
from concurrent.futures import Future, TimeoutError as FutureTimeout
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from time import monotonic
from types import SimpleNamespace
from uuid import UUID, uuid4

import requests
from fastapi import HTTPException
from pydantic import RootModel

from app.models.chart import ChartResponse
from app.models.person_centric_findings import PersonCentricFindings
from app.models.report import ReportResponse, ReportType
from app.services.dossier import build_chart_dossier

OPENAI_URL = "https://api.openai.com/v1/responses"
OPENAI_TIMEOUT = (5, 60)
MAX_OUTPUT_TOKENS = 3000
DEFAULT_REPORT_MODEL = "gpt-6.1-terra"
REPORT_VERSION = 3
REPORT_TTL_SECONDS = 30 * 60
MAX_REPORTS = 64
MAX_IN_FLIGHT = 4
RATE_WINDOW_SECONDS = 60 * 60
MAX_OWNER_GENERATIONS = 4
MAX_GLOBAL_GENERATIONS = 24

PLAYBOOK = (Path(__file__).resolve().parents[1] / "prompts" / "playbook_v1.md").read_text(
    encoding="utf-8"
)


def _generate(key: str, model: str, dossier: str) -> tuple[str, PersonCentricFindings]:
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
                "schema": PersonCentricFindings.model_json_schema(),
            }
        },
    }
    if model == DEFAULT_REPORT_MODEL or model.startswith(f"{DEFAULT_REPORT_MODEL}-"):
        payload["reasoning"] = {"effort": "low"}
    try:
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
            raise HTTPException(502, "OpenAI returned an incomplete report.")
        content = []
        for item in data["output"]:
            if item["type"] != "message" or item.get("role") != "assistant":
                continue
            for part in item["content"]:
                if part["type"] == "refusal":
                    raise HTTPException(502, "OpenAI declined to generate the report.")
                if part["type"] == "output_text":
                    content.append(part["text"])
        document = PersonCentricFindings.model_validate_json("".join(content))
        resolved_model = data.get("model")
        if not isinstance(resolved_model, str) or not resolved_model:
            resolved_model = model
        return resolved_model, document
    except requests.Timeout:
        raise HTTPException(504, "OpenAI timed out.") from None
    except requests.HTTPError as exc:
        if exc.response is not None and exc.response.status_code == 429:
            raise HTTPException(503, "OpenAI is temporarily unavailable for reports.") from None
        raise HTTPException(502, "OpenAI could not generate the report.") from None
    except (requests.RequestException, KeyError, TypeError, ValueError, AttributeError):
        raise HTTPException(502, "OpenAI did not return a valid grounded report.") from None


@dataclass(frozen=True)
class ReportScope:
    owner: UUID
    profile: UUID
    chart_hash: str
    report_type: ReportType
    version: int = REPORT_VERSION


class ReportCache:
    def __init__(self):
        self._lock = Lock()
        self._documents: OrderedDict[
            tuple[ReportScope, str], tuple[float, ReportResponse]
        ] = OrderedDict()
        self._pending: dict[tuple[ReportScope, str], Future[ReportResponse]] = {}
        self._attempts: deque[tuple[float, UUID]] = deque()

    def _prune(self, now: float):
        for key, (expiry, _) in list(self._documents.items()):
            if expiry <= now:
                del self._documents[key]
        while self._attempts and self._attempts[0][0] <= now - RATE_WINDOW_SECONDS:
            self._attempts.popleft()

    def find(self, scope: ReportScope, report_id: str) -> ReportResponse:
        with self._lock:
            self._prune(monotonic())
            for (cached_scope, _), (_, document) in self._documents.items():
                if cached_scope == scope and document.report_id == report_id:
                    return document
        raise HTTPException(404, "This report has expired or is unavailable. Generate a new report.")

    def get_or_create(
        self, scope: ReportScope, chart: ChartResponse, model: str, api_key: str
    ) -> ReportResponse:
        cache_key = (scope, model)
        with self._lock:
            now = monotonic()
            self._prune(now)
            if cache_key in self._documents:
                self._documents.move_to_end(cache_key)
                return self._documents[cache_key][1]
            pending = self._pending.get(cache_key)
            if pending is None:
                if len(self._pending) >= MAX_IN_FLIGHT:
                    raise HTTPException(503, "Report generation is busy. Try again later.")
                owner_attempts = sum(owner == scope.owner for _, owner in self._attempts)
                if (
                    len(self._attempts) >= MAX_GLOBAL_GENERATIONS
                    or owner_attempts >= MAX_OWNER_GENERATIONS
                ):
                    raise HTTPException(
                        429, "Report generation limit reached. Try again later."
                    )
                job = Future()
                self._pending[cache_key] = job
                self._attempts.append((now, scope.owner))

        if pending is not None:
            try:
                return pending.result(timeout=sum(OPENAI_TIMEOUT) + 5)
            except FutureTimeout:
                raise HTTPException(504, "Report generation timed out.") from None

        try:
            dossier = build_chart_dossier(chart.data)
            resolved_model, document = _generate(api_key, model, dossier)
            response = ReportResponse(
                profile_id=scope.profile,
                report_type=scope.report_type,
                model=resolved_model,
                report_id=str(uuid4()),
                report=document,
            )
        except BaseException as exc:
            with self._lock:
                job.set_exception(exc)
                del self._pending[cache_key]
            raise

        with self._lock:
            self._documents[cache_key] = (monotonic() + REPORT_TTL_SECONDS, response)
            while len(self._documents) > MAX_REPORTS:
                self._documents.popitem(last=False)
            job.set_result(response)
            del self._pending[cache_key]
        return response


report_cache = ReportCache()


def get_report(
    owner: UUID,
    profile_id: UUID,
    report_type: ReportType,
    chart: ChartResponse,
    report_id: str | None = None,
) -> ReportResponse:
    scope = ReportScope(owner, profile_id, chart.input_hash, report_type)
    if report_id is not None:
        return report_cache.find(scope, report_id)
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    model = os.environ.get("OPENAI_MODEL", "").strip() or DEFAULT_REPORT_MODEL
    if not api_key:
        raise HTTPException(503, "Reporting requires OPENAI_API_KEY.")
    return report_cache.get_or_create(scope, chart, model, api_key)


def get_natal_report(
    owner: UUID,
    profile_id: UUID,
    report_type: ReportType,
    chart: ChartResponse,
    report_id: str | None = None,
) -> SimpleNamespace:
    # The existing PDF exporter consumes a four-section rendering of the cached report.
    findings = get_report(owner, profile_id, report_type, chart, report_id).report
    core = findings.core_tension
    retro = findings.retroactive_check
    personal = [*findings.strengths, *findings.blind_spots]
    timing = findings.timing_outlook
    receipts = {
        "chart_overview": core.receipts,
        "planetary_themes": [receipt for finding in personal for receipt in finding.receipts],
        "dasha_themes": [
            *retro.receipts,
            *(receipt for window in timing for receipt in window.receipts),
        ],
    }
    receipts["ashtakavarga_themes"] = [
        receipt
        for section in receipts.values()
        for receipt in section
        if "SAV" in receipt.upper() or "BAV" in receipt.upper()
    ]
    evidence = {
        receipt: SimpleNamespace(id=str(index), label="Chart evidence", detail=receipt)
        for index, receipt in enumerate(
            dict.fromkeys(receipt for section in receipts.values() for receipt in section), 1
        )
    }
    return SimpleNamespace(
        report=SimpleNamespace(
            chart_overview=f"{findings.headline}\n\n{core.title}\n{core.verdict}",
            planetary_themes="\n\n".join(f"{item.title}\n{item.verdict}" for item in personal),
            dasha_themes="\n\n".join([
                f"{retro.window}\n{retro.likely_theme}",
                *(f"{window.window}\n{window.focus}\n{window.caution}" for window in timing),
            ]),
            ashtakavarga_themes="",
        ),
        evidence=list(evidence.values()),
        section_evidence=RootModel({
            section: [evidence[receipt].id for receipt in dict.fromkeys(items)]
            for section, items in receipts.items()
        }),
    )
