from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

Receipt = Annotated[str, Field(description="Exact supporting fact from the chart dossier.")]
Receipts = Annotated[list[Receipt], Field(min_length=1)]


class Finding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(description="Short title for the synthesized insight.")
    verdict: str = Field(description="Two to three sentences of synthesized insight.")
    receipts: Receipts


class PastValidation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    period: str = Field(description="Plain-English past time span, e.g. 'Early 2023 to early 2025'.")
    title: str = Field(description="Short plain-English title for that stretch of life.")
    verdict: str = Field(
        description="Two to three sentences about concrete experiences the reader can confirm or reject."
    )
    receipts: Receipts


class PersonCentricFindings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    headline: str = Field(description="One-line core identity hook.")
    core_tension: Finding
    strengths: list[Finding] = Field(min_length=2, max_length=3)
    blind_spots: list[Finding] = Field(min_length=2, max_length=3)
    past_validations: list[PastValidation] = Field(
        min_length=2, max_length=3, description="Past checkpoints, oldest first."
    )
    # No Field(description=...) here: OpenAI rejects keywords beside a "$ref".
    present_chapter: Finding
