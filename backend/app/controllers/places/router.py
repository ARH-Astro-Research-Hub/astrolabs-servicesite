from datetime import date, datetime, timezone
from typing import Annotated
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import requests
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, TypeAdapter, ValidationError

from app.controllers.auth.router import require_user

router = APIRouter(prefix="/api/v1/places", tags=["Places"])
Owner = Annotated[UUID, Depends(require_user)]


class Place(BaseModel):
    id: int
    name: str
    admin1: str = ""
    country: str = ""
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    timezone: str


class BirthLocalTime(BaseModel):
    birth_date: date = Field(le=date(9879, 12, 31))
    birth_time: str = Field(pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
    timezone: str = Field(min_length=1, max_length=100)


places = TypeAdapter(list[Place])


@router.get("")
def search_places(
    query: Annotated[str, Query(min_length=2, max_length=100)], owner: Owner
) -> list[Place]:
    try:
        response = requests.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": query, "count": 8, "language": "en", "format": "json"},
            timeout=(3, 5),
        )
        response.raise_for_status()
        results = response.json().get("results", [])
        return places.validate_python(
            [item for item in results if item.get("timezone")]
        )
    except (
        requests.RequestException,
        ValidationError,
        TypeError,
        AttributeError,
        ValueError,
    ):
        raise HTTPException(
            502, "Place search is unavailable. Try again or enter coordinates manually."
        ) from None


@router.post("/offset")
def birth_offsets(payload: BirthLocalTime, owner: Owner) -> list[str]:
    try:
        zone = ZoneInfo(payload.timezone)
    except (ZoneInfoNotFoundError, ValueError):
        raise HTTPException(
            422, "The selected place has an unknown time zone."
        ) from None

    local = datetime.fromisoformat(f"{payload.birth_date}T{payload.birth_time}")
    offsets = []
    for fold in (0, 1):
        candidate = local.replace(tzinfo=zone, fold=fold)
        try:
            round_trip = candidate.astimezone(timezone.utc).astimezone(zone)
        except OverflowError:
            raise HTTPException(
                422, "The birth time is outside the supported date range."
            ) from None
        if round_trip.replace(tzinfo=None) != local:
            continue
        delta = candidate.utcoffset()
        minutes, seconds = divmod(int(delta.total_seconds()), 60)
        if seconds:
            raise HTTPException(
                422,
                "This historical UTC offset includes seconds, which chart calculations do not support.",
            )
        if abs(minutes) > 14 * 60:
            raise HTTPException(
                422,
                "The UTC offset is outside the range supported by chart calculations.",
            )
        hours, remainder = divmod(abs(minutes), 60)
        offset = f"{'-' if minutes < 0 else '+'}{hours:02}:{remainder:02}"
        if offset not in offsets:
            offsets.append(offset)
    if not offsets:
        raise HTTPException(
            422,
            "This local time was skipped when clocks changed. Check the recorded birth time.",
        )
    return offsets
