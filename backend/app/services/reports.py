import json
import os
from collections import OrderedDict, deque
from concurrent.futures import Future, TimeoutError as FutureTimeout
from dataclasses import dataclass
from threading import Lock
from time import monotonic
from uuid import UUID, uuid4

import requests
from fastapi import HTTPException

from app.astro_core.aspects import graha_aspects
from app.astro_core.house_relationships import (
    dispositors,
    house_lord_placements,
    house_of_sign,
    sign_exchanges,
)
from app.astro_core.longitude import SIGNS
from app.models.chart import ChartResponse
from app.models.planets import TRADITIONAL_GRAHAS
from app.models.report import (
    GroundedNatalOverview,
    ReportEvidence,
    ReportResponse,
    ReportType,
)

OPENAI_URL = "https://api.openai.com/v1/responses"
OPENAI_TIMEOUT = (5, 60)
MAX_OUTPUT_TOKENS = 2400
REPORT_VERSION = 1
REPORT_TTL_SECONDS = 30 * 60
MAX_REPORTS = 64
MAX_IN_FLIGHT = 4
RATE_WINDOW_SECONDS = 60 * 60
MAX_OWNER_GENERATIONS = 4
MAX_GLOBAL_GENERATIONS = 24

SECTION_PREFIXES = {
    "chart_overview": ("lagna", "planet-", "lord-"),
    "planetary_themes": ("planet-", "lord-", "aspect-", "dispositor-", "exchange-"),
    "dasha_themes": ("dasha-",),
    "ashtakavarga_themes": ("sav-",),
}


def build_evidence(chart: ChartResponse) -> list[ReportEvidence]:
    data = chart.data
    lagna = data.lagna.position
    positions = {name: data.planets[name].position for name in TRADITIONAL_GRAHAS}
    longitudes = {name: position.longitude for name, position in positions.items()}
    evidence = [
        ReportEvidence(
            id="lagna",
            label="Lagna",
            detail=f"{lagna.rashi} ascendant, {lagna.nakshatra} pada {lagna.pada}.",
        )
    ]
    for name, position in positions.items():
        house = house_of_sign(lagna.rashi_num, position.rashi_num)
        evidence.append(
            ReportEvidence(
                id=f"planet-{name.lower()}",
                label=f"{name} placement",
                detail=(
                    f"{name} is in {position.rashi}, whole-sign house {house}, "
                    f"{position.nakshatra} pada {position.pada}."
                ),
            )
        )
    for link in house_lord_placements(lagna.longitude, longitudes):
        if link.house in (1, 7, 10) and link.lord_house is not None:
            evidence.append(
                ReportEvidence(
                    id=f"lord-{link.house}",
                    label=f"House {link.house} lord",
                    detail=(
                        f"{link.lord} rules house {link.house} "
                        f"and sits in house {link.lord_house}."
                    ),
                )
            )
    for aspect in graha_aspects(longitudes)[:6]:
        evidence.append(
            ReportEvidence(
                id=f"aspect-{aspect.aspecting.lower()}-{aspect.aspected.lower()}-{aspect.count}",
                label=f"{aspect.aspecting} aspect to {aspect.aspected}",
                detail=(
                    f"{aspect.aspecting} casts its full sign aspect at count {aspect.count} "
                    f"to {aspect.aspected} in {SIGNS[aspect.target_sign - 1]}."
                ),
            )
        )
    for link in dispositors(longitudes):
        if link.body != link.dispositor:
            evidence.append(
                ReportEvidence(
                    id=f"dispositor-{link.body.lower()}",
                    label=f"{link.body} dispositor",
                    detail=(
                    f"{link.dispositor} rules {SIGNS[link.sign - 1]}, where {link.body} sits."
                ),
                )
            )
    for exchange in sign_exchanges(longitudes):
        evidence.append(
            ReportEvidence(
                id=f"exchange-{exchange.first.lower()}-{exchange.second.lower()}",
                label="Sign exchange",
                detail=(
                    f"{exchange.first} is in {SIGNS[exchange.first_sign - 1]}, ruled by "
                    f"{exchange.second}, and {exchange.second} is in "
                    f"{SIGNS[exchange.second_sign - 1]}, ruled by {exchange.first}."
                ),
            )
        )

    birth = data.calculation_metadata.birth_instant_utc
    periods = [
        (index, period)
        for index, period in enumerate(data.dasha_tree, 1)
        if period.end > birth
    ]
    if not periods:
        raise HTTPException(409, "This chart has no Dasha periods extending past birth.")
    seconds_per_year = 365.25 * 86400
    for index, period in periods[:4]:
        start = (period.start - birth).total_seconds() / seconds_per_year
        end = (period.end - birth).total_seconds() / seconds_per_year
        evidence.append(
            ReportEvidence(
                id=f"dasha-{index}",
                label=f"{period.planet} Mahadasha",
                detail=(
                    f"{period.planet} Mahadasha spans approximately "
                    f"{start:.2f} to {end:.2f} years relative to birth."
                ),
            )
        )
    sav = ", ".join(f"{sign} {value}" for sign, value in zip(SIGNS, data.sav))
    evidence.append(
        ReportEvidence(
            id="sav-by-sign",
            label="Sarvashtakavarga by sign",
            detail=f"SAV bindus by sign: {sav}. Total {sum(data.sav)}.",
        )
    )
    return evidence


def _generate(
    key: str, model: str, evidence: list[ReportEvidence]
) -> tuple[str, GroundedNatalOverview]:
    allowed_ids = {
        section: [item.id for item in evidence if item.id.startswith(prefixes)]
        for section, prefixes in SECTION_PREFIXES.items()
    }
    context = {
        "evidence": [item.model_dump() for item in evidence],
        "allowed_evidence_by_section": allowed_ids,
    }
    payload = {
        "model": model,
        "store": False,
        "max_output_tokens": MAX_OUTPUT_TOKENS,
        "input": [
            {
                "role": "system",
                "content": (
                    "Write a concise Vedic astrology natal overview in four sections. "
                    "Use only the supplied chart facts and distinguish them from reflective "
                    "interpretations. Avoid deterministic predictions and medical, legal, "
                    "or financial advice. Discuss the Dasha periods as relative ages and "
                    "the SAV bindus as traditional counts. Give each section one to five "
                    "distinct IDs from its allowed evidence. Cite only evidence used in the "
                    "section. Put the IDs in section_evidence and keep the report text readable."
                ),
            },
            {"role": "user", "content": json.dumps(context, separators=(",", ":"))},
        ],
        "text": {
            "format": {
                "type": "json_schema",
                "name": "grounded_natal_overview",
                "strict": True,
                "schema": GroundedNatalOverview.model_json_schema(),
            }
        },
    }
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
        document = GroundedNatalOverview.model_validate_json("".join(content))
        for section, ids in document.section_evidence.model_dump().items():
            if len(set(ids)) != len(ids) or not set(ids).issubset(allowed_ids[section]):
                raise ValueError("Invalid evidence references")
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
            evidence = build_evidence(chart)
            resolved_model, document = _generate(api_key, model, evidence)
            response = ReportResponse(
                profile_id=scope.profile,
                report_type=scope.report_type,
                model=resolved_model,
                report_id=str(uuid4()),
                evidence=evidence,
                report=document.report,
                section_evidence=document.section_evidence,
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


def get_natal_report(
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
    model = os.environ.get("OPENAI_MODEL", "").strip()
    if not api_key or not model:
        raise HTTPException(503, "Reporting requires OPENAI_API_KEY and OPENAI_MODEL.")
    return report_cache.get_or_create(scope, chart, model, api_key)
