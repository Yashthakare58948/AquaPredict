"""Run the complete data ingestion pipeline.

Usage:
  python scripts/ingest_all.py [--skip-reservoirs] [--only rainfall]

The balanced backfill uses cached government files in data/raw. Re-run after
downloading fresh files from the sources listed on the Data Sources page.
"""

import argparse
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.database.session import SessionLocal  # noqa: E402
from app.ingestion.pipeline import (  # noqa: E402
    ingest_groundwater,
    ingest_groundwater_telemetry,
    ingest_imd_district_rainfall,
    ingest_imd_state_rainfall,
    ingest_imd_subdivision_rainfall,
    ingest_reservoirs,
    ingest_wrd_rainfall,
    seed_reference,
)


def run(name, fn, db):
    print(f"\n== {name} ==")
    try:
        result = fn(db)
        print("OK", result)
        return True
    except Exception as exc:  # noqa: BLE001
        print("FAILED", exc)
        traceback.print_exc()
        return False


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-reservoirs", action="store_true")
    parser.add_argument("--only", choices=["rainfall", "groundwater", "reservoirs"], default=None)
    args = parser.parse_args()

    with SessionLocal() as db:
        print("Reference:", seed_reference(db))
        jobs = []
        if args.only in (None, "rainfall"):
            jobs += [
                ("IMD subdivision monthly rainfall", ingest_imd_subdivision_rainfall),
                ("WRD district daily rainfall", ingest_wrd_rainfall),
                ("IMD district daily rainfall", ingest_imd_district_rainfall),
                ("IMD state daily rainfall", ingest_imd_state_rainfall),
            ]
        if args.only in (None, "groundwater"):
            jobs += [
                ("CGWB quarterly groundwater", ingest_groundwater),
                ("Maharashtra GSDA groundwater telemetry", ingest_groundwater_telemetry),
            ]
        if args.only in (None, "reservoirs") and not args.skip_reservoirs:
            jobs.append(("WRD reservoir storage PDFs", ingest_reservoirs))
        failed = 0
        for name, fn in jobs:
            if not run(name, fn, db):
                failed += 1
        print(f"\nIngestion complete. Failed jobs: {failed}")
        if failed:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
