from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.database import get_session
from app.models.report import CreateReportRequest, ReportResponse
from app.controllers.auth.router import require_user
from app.services.profiles import load_profile
from app.services.report_pdf import natal_pdf
from app.services.reports import generate_natal_overview

router = APIRouter(prefix="/api/v1/reports", tags=["Reports"])


@router.post("")
def create_report(
    payload: CreateReportRequest,
    owner: Annotated[UUID, Depends(require_user)],
    session: Annotated[Session, Depends(get_session)],
) -> ReportResponse:
    with session.begin():
        profile = load_profile(session, owner, payload.profile_id)
    model, report = generate_natal_overview(profile.chart)
    return ReportResponse(
        profile_id=payload.profile_id,
        report_type=payload.report_type,
        model=model,
        report=report,
    )


@router.post(
    "/pdf",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
def download_report(
    payload: CreateReportRequest,
    owner: Annotated[UUID, Depends(require_user)],
    session: Annotated[Session, Depends(get_session)],
) -> Response:
    with session.begin():
        profile = load_profile(session, owner, payload.profile_id)
    _, report = generate_natal_overview(profile.chart)
    return Response(
        content=natal_pdf(profile.label, report),
        media_type="application/pdf",
        headers={
            "Content-Disposition": 'attachment; filename="astra-natal-overview.pdf"'
        },
    )
