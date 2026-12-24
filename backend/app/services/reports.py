import json
import os

import requests
from fastapi import HTTPException

from app.models.chart import ChartResponse, DashaPeriod
from app.models.report import NatalOverview

GROK_URL = "https://api.x.ai/v1/responses"
DEFAULT_MODEL = "grok-4.7"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = "openai/gpt-oss-120b"


def _dasha_context(periods: list[DashaPeriod], birth):
    # Relative ages preserve timing without disclosing the chart's birth timestamp.
    return [
        {
            "planet": period.planet,
            "start_age_years": round(
                (period.start - birth).total_seconds() / (365.25 * 86400), 2
            ),
            "end_age_years": round(
                (period.end - birth).total_seconds() / (365.25 * 86400), 2
            ),
            "sub_periods": _dasha_context(period.sub_periods, birth),
        }
        for period in periods
    ]


def generate_natal_overview(chart: ChartResponse) -> tuple[str, NatalOverview]:
    provider = os.environ.get("REPORT_PROVIDER", "").strip().lower() or "grok"
    if provider == "grok":
        name, model, url = "Grok", DEFAULT_MODEL, GROK_URL
        key_name, model_name = "XAI_API_KEY", "XAI_MODEL"
    elif provider == "groq":
        name, model, url = "Groq", GROQ_MODEL, GROQ_URL
        key_name, model_name = "GROQ_API_KEY", "GROQ_MODEL"
    else:
        raise HTTPException(503, "The report provider setting is invalid.")

    key = os.environ.get(key_name, "").strip()
    if not key:
        raise HTTPException(503, f"{name} reporting is not configured. Set {key_name}.")
    model = os.environ.get(model_name, "").strip() or model

    # Keep birth metadata and the new position fields outside the report payload.
    context = chart.data.model_dump(
        mode="json",
        exclude_computed_fields=True,
        exclude={
            "calculation_metadata": True,
            "dasha_tree": True,
            "planets": {"__all__": {"longitude_speed_deg_per_day"}},
        },
    )
    context["ayanamsa"] = chart.ayanamsa
    context["dasha_tree"] = _dasha_context(
        chart.data.dasha_tree, chart.data.dasha_tree[0].start
    )
    messages = [
        {
            "role": "system",
            "content": (
                "Write a concise Vedic astrology natal overview using only this chart. "
                "Ground each section in specific provided placements or values. "
                "Treat interpretations as reflective themes and avoid deterministic "
                "predictions or medical, legal, or financial advice. "
                "Dasha ages are approximate elapsed years from birth. BAV and SAV are Aries first."
            ),
        },
        {"role": "user", "content": json.dumps(context, separators=(",", ":"))},
    ]
    schema = {
        "name": "natal_overview",
        "schema": NatalOverview.model_json_schema(),
        "strict": True,
    }
    if provider == "groq":
        payload = {
            "model": model,
            "messages": messages,
            "response_format": {"type": "json_schema", "json_schema": schema},
        }
    else:
        payload = {
            "model": model,
            "store": False,
            "input": messages,
            "text": {"format": {"type": "json_schema", **schema}},
        }

    try:
        response = requests.post(
            url,
            headers={"Authorization": f"Bearer {key}"},
            json=payload,
            timeout=(5, 90),
        )
        response.raise_for_status()
        data = response.json()
        if provider == "groq":
            choice = data["choices"][0]
            if choice["finish_reason"] != "stop":
                raise ValueError("Incomplete provider response")
            content = choice["message"]["content"]
        else:
            if data["status"] != "completed":
                raise ValueError("Incomplete provider response")
            content = "".join(
                part["text"]
                for item in data["output"]
                if item["type"] == "message" and item.get("role") == "assistant"
                for part in item["content"]
                if part["type"] == "output_text"
            )
        return data.get("model") or model, NatalOverview.model_validate_json(content)
    except requests.Timeout:
        raise HTTPException(504, f"{name} timed out.") from None
    except requests.HTTPError as exc:
        if exc.response is not None and exc.response.status_code in {401, 403}:
            raise HTTPException(
                502, f"{name} denied access. Check {key_name} and model access."
            ) from None
        if exc.response is not None and exc.response.status_code == 429:
            raise HTTPException(
                503, f"{name} rate limit reached. Try again later."
            ) from None
        raise HTTPException(502, f"{name} could not generate the report.") from None
    except (
        requests.RequestException,
        KeyError,
        IndexError,
        TypeError,
        ValueError,
        AttributeError,
    ):
        raise HTTPException(502, f"{name} did not return a valid report.") from None
