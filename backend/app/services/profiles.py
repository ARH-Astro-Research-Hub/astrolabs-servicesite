from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.models.chart import ChartResponse
from app.models.entities import ChartCalculation, Profile
from app.models.profile import ProfileDetail, ProfileSummary
from app.repositories.charts import locked_calculation
from app.services.birthchart.cache import CHART_SECTIONS, ensure_full_chart, read_chart


def summarize(profile):
    return ProfileSummary(
        profile_id=profile.id,
        label=profile.name,
        created_at=profile.created_at,
        birth_date=profile.birth_date,
        birth_time=profile.birth_time,
        birth_place=profile.birth_place,
    )


def create_profile(session, owner_id, payload, ayanamsa):
    with session.begin():
        # Reserve the label before calling VedAstro. The transaction rolls back if the chart fails.
        row = locked_calculation(session, payload.birth, ayanamsa)
        profile = session.scalars(
            insert(Profile)
            .values(
                user_id=owner_id,
                name=payload.label,
                calculation_id=row.id,
                birth_date=payload.birth.birth_date,
                birth_time=payload.birth.birth_time,
                birth_place=payload.birth.location_name,
            )
            .on_conflict_do_nothing(index_elements=[Profile.user_id, Profile.name])
            .returning(Profile)
        ).one_or_none()
        if profile is None:
            raise HTTPException(409, "A profile already uses this label.")
        ensure_full_chart(row, payload.birth)
        result = summarize(profile)
    return result


def list_profiles(session, owner_id):
    profiles = session.scalars(
        select(Profile)
        .where(Profile.user_id == owner_id)
        .order_by(Profile.created_at.desc(), Profile.id.desc())
    )
    return [summarize(profile) for profile in profiles]


def load_profile(session, owner_id, profile_id):
    result = session.execute(
        select(Profile, ChartCalculation)
        .join(ChartCalculation, ChartCalculation.id == Profile.calculation_id)
        .where(Profile.id == profile_id, Profile.user_id == owner_id)
    ).one_or_none()
    if result is None:
        raise HTTPException(404, "Profile not found.")
    profile, row = result
    if any(getattr(row, key) is None for key in CHART_SECTIONS):
        raise HTTPException(409, "The saved chart is incomplete.")
    return ProfileDetail(
        **summarize(profile).model_dump(),
        chart=ChartResponse(
            input_hash=row.input_hash, ayanamsa=row.ayanamsa, data=read_chart(row)
        ),
    )
