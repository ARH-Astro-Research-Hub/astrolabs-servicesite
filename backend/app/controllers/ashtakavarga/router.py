from enum import Enum
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.controllers.auth.router import require_user
from app.database import get_session
from app.models.chart import AshtakavargaResponse, PlanetAshtakavargaResponse
from app.schemas import BirthChartRequest
from app.services.ashtakavarga.service import get_ashtakavarga, get_planet_ashtakavarga


class BAVPlanet(str, Enum):
    Sun = "Sun"
    Moon = "Moon"
    Mars = "Mars"
    Mercury = "Mercury"
    Jupiter = "Jupiter"
    Venus = "Venus"
    Saturn = "Saturn"


router = APIRouter(
    prefix="/api/v1/astrology/ashtakavarga", tags=["Ashtakavarga"],
    dependencies=[Depends(require_user)],
)


@router.post("", response_model=AshtakavargaResponse, operation_id="GetAshtagavarga")
def get_ashtagavarga(
    birth: BirthChartRequest,
    request: Request,
    session: Annotated[Session, Depends(get_session)],
):
    ayanamsa = request.app.state.ayanamsa
    key, data = get_ashtakavarga(session, birth, ayanamsa)
    return AshtakavargaResponse(input_hash=key, ayanamsa=ayanamsa, data=data)


@router.post(
    "/{planet}",
    response_model=PlanetAshtakavargaResponse,
    operation_id="GetAshagavargaPerPlanet",
)
def get_ashagavarga(
    planet: BAVPlanet,
    birth: BirthChartRequest,
    request: Request,
    session: Annotated[Session, Depends(get_session)],
):
    ayanamsa = request.app.state.ayanamsa
    key, bav = get_planet_ashtakavarga(session, birth, ayanamsa, planet.value)
    return PlanetAshtakavargaResponse(
        input_hash=key, ayanamsa=ayanamsa, planet=planet.value, bav=bav
    )
