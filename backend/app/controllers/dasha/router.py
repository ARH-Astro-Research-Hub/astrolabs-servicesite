from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.controllers.auth.router import require_user
from app.database import get_session
from app.models.chart import DashaPeriod
from app.schemas import BirthChartRequest
from app.services.birthchart.cache import get_cached_dasha


class DashaResponse(BaseModel):
    input_hash: str
    ayanamsa: str
    system: Literal["VimshottariJanma"] = "VimshottariJanma"
    dasha_tree: list[DashaPeriod]


router = APIRouter(
    prefix="/api/v1/astrology", tags=["Dasha"],
    dependencies=[Depends(require_user)],
)


@router.post("/dasha", operation_id="GetDasha")
def get_dasha(
    birth: BirthChartRequest,
    request: Request,
    session: Annotated[Session, Depends(get_session)],
) -> DashaResponse:
    ayanamsa = request.app.state.ayanamsa
    key, periods = get_cached_dasha(session, birth, ayanamsa)
    return DashaResponse(input_hash=key, ayanamsa=ayanamsa, dasha_tree=periods)
