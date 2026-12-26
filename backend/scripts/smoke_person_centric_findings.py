"""Run from backend with a dossier path and OPENAI_API_KEY configured."""

import os
import sys
from pathlib import Path

import requests

from app.models.person_centric_findings import PersonCentricFindings

if __name__ == "__main__":
    playbook = Path(__file__).resolve().parents[1] / "app/prompts/playbook_v1.md"
    format_config = {"type": "json_schema", "name": "PersonCentricFindings", "strict": True,
                     "schema": PersonCentricFindings.model_json_schema()}
    response = requests.post(
        "https://api.openai.com/v1/responses",
        headers={"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"},
        json={
            "model": "gpt-6.1-terra", "store": False, "max_output_tokens": 3000,
            "reasoning": {"effort": "low"}, "instructions": playbook.read_text(),
            "input": Path(sys.argv[1]).read_text(), "text": {"format": format_config},
        },
        timeout=120,
        allow_redirects=False,
    )
    response.raise_for_status()
    result = response.json()
    text = "".join(
        part["text"] for item in result["output"] if item["type"] == "message"
        for part in item["content"] if part["type"] == "output_text"
    )
    if result["status"] != "completed" or not text:
        raise SystemExit(f"No complete structured output (status: {result['status']}).")
    print(PersonCentricFindings.model_validate_json(text).model_dump_json(indent=2))
