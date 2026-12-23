import hashlib
import json
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.models.entities import ChartCalculation


def canonical_inputs(birth, ayanamsa):
    # Location labels and profile names do not affect calculations.
    moment = datetime.fromisoformat(
        f"{birth.birth_date}T{birth.birth_time}:00{birth.timezone_offset}"
    )
    return {
        "instant": moment.astimezone(timezone.utc).isoformat(),
        "latitude": 0.0 if birth.latitude == 0 else birth.latitude,
        "longitude": 0.0 if birth.longitude == 0 else birth.longitude,
        "ayanamsa": ayanamsa,
        "calculation_version": 2,
    }


def input_hash(birth, ayanamsa):
    return hashlib.sha256(
        json.dumps(
            canonical_inputs(birth, ayanamsa), sort_keys=True, separators=(",", ":")
        ).encode()
    ).hexdigest()


def locked_calculation(session, birth, ayanamsa):
    key = input_hash(birth, ayanamsa)
    session.execute(
        insert(ChartCalculation)
        .values(
            id=uuid4(),
            input_hash=key,
            birth_inputs=canonical_inputs(birth, ayanamsa),
            ayanamsa=ayanamsa,
        )
        .on_conflict_do_nothing(index_elements=["input_hash"])
    )
    # Serialize cache fills for identical input across workers; rollback partial failures.
    return session.scalar(
        select(ChartCalculation)
        .where(ChartCalculation.input_hash == key)
        .with_for_update()
    )
