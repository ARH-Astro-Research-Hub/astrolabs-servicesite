from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.database import get_session
from app.models.chart import ChartResponse
from app.schemas import BirthChartRequest
from app.services.birthchart.cache import get_cached_chart

router = APIRouter(prefix="/api/v1/astrology", tags=["Birth chart"])


@router.post("/birthchart", response_model=ChartResponse, operation_id="GetBirthchart")
def get_birthchart(
    birth: BirthChartRequest,
    request: Request,
    session: Annotated[Session, Depends(get_session)],
):
    ayanamsa = request.app.state.ayanamsa
    key, data = get_cached_chart(session, birth, ayanamsa)
    return ChartResponse(input_hash=key, ayanamsa=ayanamsa, data=data)
