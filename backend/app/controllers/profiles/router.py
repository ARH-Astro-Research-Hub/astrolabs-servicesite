from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.controllers.auth.router import require_user
from app.database import get_session
from app.models.profile import CreateProfileRequest, ProfileDetail, ProfileSummary
from app.services import profiles

router = APIRouter(prefix="/api/v1/profiles", tags=["Profiles"])

Owner = Annotated[UUID, Depends(require_user)]
Database = Annotated[Session, Depends(get_session)]


@router.post("", status_code=201)
def create_profile(
    payload: CreateProfileRequest, request: Request, owner: Owner, session: Database
) -> ProfileSummary:
    return profiles.create_profile(session, owner, payload, request.app.state.ayanamsa)


@router.get("")
def list_profiles(owner: Owner, session: Database) -> list[ProfileSummary]:
    return profiles.list_profiles(session, owner)


@router.get("/{profile_id}")
def get_profile(profile_id: UUID, owner: Owner, session: Database) -> ProfileDetail:
    return profiles.load_profile(session, owner, profile_id)
