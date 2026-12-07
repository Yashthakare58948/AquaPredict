"""Recompute the Maharashtra district water-scarcity screening index."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.analytics.risk import compute_district_risk  # noqa: E402
from app.database.session import SessionLocal  # noqa: E402


def main() -> None:
    with SessionLocal() as db:
        result = compute_district_risk(db)
        print(
            f"Risk computed as of {result['as_of']}: "
            f"{result['districts_scored']}/{result['districts_total']} districts scored, "
            f"state average {result['state_risk_score']}"
        )
        for item in sorted(result["districts"], key=lambda row: row["risk_score"] or 0, reverse=True)[:10]:
            print(item["district"], item["risk_score"], item["risk_category"])


if __name__ == "__main__":
    main()
