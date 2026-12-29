from sqlalchemy import select

from app.models.entities import Report


def _matching(profile_id, report_type, input_hash, version):
    # Callers must already have checked that the profile belongs to the requester.
    return select(Report).where(
        Report.profile_id == profile_id,
        Report.report_type == report_type,
        Report.input_hash == input_hash,
        Report.version == version,
    )


def latest(session, profile_id, report_type, input_hash, version):
    return session.scalar(
        _matching(profile_id, report_type, input_hash, version)
        .order_by(Report.created_at.desc())
        .limit(1)
    )


def by_id(session, report_id, profile_id, report_type, input_hash, version):
    return session.scalar(
        _matching(profile_id, report_type, input_hash, version).where(Report.id == report_id)
    )


def add(session, **values):
    row = Report(**values)
    session.add(row)
    session.flush()
    session.refresh(row)
    return row
