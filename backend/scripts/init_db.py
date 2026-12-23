"""Run from backend: uv run python -m scripts.init_db (new databases only)."""

from app.database import get_engine
from app.models.entities import Base

if __name__ == "__main__":
    Base.metadata.create_all(get_engine())
