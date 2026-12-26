from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

Receipt = Annotated[str, Field(description="Exact supporting fact from the chart dossier.")]
Receipts = Annotated[list[Receipt], Field(min_length=1)]


class Finding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(description="Short title for the synthesized insight.")
    verdict: str = Field(description="Two to three sentences of synthesized insight.")
    receipts: Receipts


class RetroactiveCheck(BaseModel):
    model_config = ConfigDict(extra="forbid")

    window: str = Field(description="Previous Antardasha dates and Mahadasha / Antardasha lords.")
    likely_theme: str = Field(description="Two to three sentences about a theme the reader can verify.")
    receipts: Receipts


class TimingWindow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    window: str = Field(description="Date range and Mahadasha / Antardasha lords.")
    focus: str = Field(description="What the phase demands and rewards.")
    caution: str = Field(description="What to avoid during the phase.")
    receipts: Receipts


class PersonCentricFindings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    headline: str = Field(description="One-line core identity hook.")
    core_tension: Finding
    strengths: list[Finding] = Field(min_length=2, max_length=3)
    blind_spots: list[Finding] = Field(min_length=2, max_length=3)
    retroactive_check: RetroactiveCheck
    timing_outlook: list[TimingWindow] = Field(
        min_length=2, max_length=3, description="Current Antardasha and the next one or two, in order."
    )
