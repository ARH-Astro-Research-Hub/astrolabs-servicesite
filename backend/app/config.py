"""Read the shared repository configuration independently of the working directory."""

import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

CONFIG_PATH = Path(__file__).resolve().parents[2] / "config.json"


class AppConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    ayanamsa: str = Field(min_length=1)


def load_config() -> AppConfig:
    return AppConfig.model_validate(json.loads(CONFIG_PATH.read_text()))
