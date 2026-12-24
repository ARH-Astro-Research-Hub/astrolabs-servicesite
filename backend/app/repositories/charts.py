import hashlib
import json
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.astro_core import CALCULATION_CACHE_VERSION
from app.models.entities import ChartCalculation


def canonical_inputs(birth, ayanamsa):
    # Location labels and profile names do not affect calculations.
    return {
        "instant": birth.utc_instant().isoformat(),
        "latitude": 0.0 if birth.latitude == 0 else birth.latitude,
        "longitude": 0.0 if birth.longitude == 0 else birth.longitude,
        "ayanamsa": ayanamsa,
        "calculation_version": CALCULATION_CACHE_VERSION,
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
