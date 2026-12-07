"""Create all tables and seed reference data."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.database.base import Base  # noqa: E402
from app.database.session import SessionLocal, engine  # noqa: E402
from app.ingestion.pipeline import seed_reference  # noqa: E402
from app.models import entities  # noqa: F401, E402


def main() -> None:
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        counts = seed_reference(db)
    print("database initialised", counts)


if __name__ == "__main__":
    main()
