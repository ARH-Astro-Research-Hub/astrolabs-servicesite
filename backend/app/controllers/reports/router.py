from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.database import get_session
from app.models.report import (
    CreateReportRequest,
    DownloadReportRequest,
    FeedbackRequest,
    ReportResponse,
)
from app.controllers.auth.router import require_user
from app.services.profiles import load_profile
from app.services.report_pdf import natal_pdf
from app.services.reports import get_report, rate_checkpoint

router = APIRouter(prefix="/api/v1/reports", tags=["Reports"])


@router.post("")
def create_report(
    payload: CreateReportRequest,
    owner: Annotated[UUID, Depends(require_user)],
    session: Annotated[Session, Depends(get_session)],
) -> ReportResponse:
    with session.begin():
        profile = load_profile(session, owner, payload.profile_id)
    return get_report(session, owner, payload.profile_id, payload.report_type, profile.chart)


@router.post("/feedback", status_code=204)
def save_feedback(
    payload: FeedbackRequest,
    owner: Annotated[UUID, Depends(require_user)],
    session: Annotated[Session, Depends(get_session)],
) -> None:
    with session.begin():
        profile = load_profile(session, owner, payload.profile_id)
    rate_checkpoint(
        session,
        payload.profile_id,
        payload.report_type,
        profile.chart,
        payload.report_id,
        payload.checkpoint,
        payload.rating,
    )


@router.post(
    "/pdf",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
def download_report(
    payload: DownloadReportRequest,
    owner: Annotated[UUID, Depends(require_user)],
    session: Annotated[Session, Depends(get_session)],
) -> Response:
    with session.begin():
        profile = load_profile(session, owner, payload.profile_id)
    report = get_report(
        session, owner, payload.profile_id, payload.report_type, profile.chart, payload.report_id
    )
    return Response(
        content=natal_pdf(profile.label, report, profile.chart.data),
        media_type="application/pdf",
        headers={
            "Content-Disposition": 'attachment; filename="astra-natal-overview.pdf"'
        },
    )
