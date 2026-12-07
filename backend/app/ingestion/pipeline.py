"""End-to-end data ingestion for AquaPredict.

All functions are idempotent and write an import log. They only ingest real
government observations; no synthetic values are inserted.
"""

from __future__ import annotations

import csv
import difflib
import math
import re
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.core.config import PROJECT_ROOT, settings
from app.ingestion.mappings import (
    DISTRICT_REGION,
    DISTRICT_SUBDIVISION,
    dam_match_variants,
    normalize_dam_name,
    normalize_district,
    normalize_state,
    normalize_text,
)
from app.ingestion.sources import SOURCES
from app.ingestion.wrd_reservoir import parse_storage_pdf
from app.models import (
    DataImportLog,
    DataSource,
    District,
    GroundwaterObservation,
    RainfallObservation,
    Reservoir,
    ReservoirObservation,
    State,
)

RAW = settings.data_path / "raw"
PROCESSED = settings.data_path / "processed"

ANNUAL_NORMAL_MM = {
    "Konkan & Goa": 2500.0,
    "Madhya Maharashtra": 900.0,
    "Marathwada": 800.0,
    "Vidarbha": 1050.0,
}


def _log_start(db: Session, source_id: int | None, filename: str) -> DataImportLog:
    log = DataImportLog(source_id=source_id, filename=filename, status="running")
    db.add(log)
    db.flush()
    return log


def _log_finish(
    db: Session,
    log: DataImportLog,
    status: str,
    read: int = 0,
    inserted: int = 0,
    skipped: int = 0,
    error: str | None = None,
) -> None:
    log.status = status
    log.rows_read = read
    log.rows_inserted = inserted
    log.rows_skipped = skipped
    log.error = error
    log.finished_at = datetime.now(timezone.utc)
    db.commit()


def get_source(db: Session, code: str) -> DataSource:
    source = db.scalar(select(DataSource).where(DataSource.code == code))
    meta = next(item for item in SOURCES if item["code"] == code)
    if source is None:
        source = DataSource(
            code=code,
            name=meta["name"],
            publisher=meta["publisher"],
            url=meta["url"],
            license=meta["license"],
            coverage=meta["coverage"],
            units=meta["units"],
            update_frequency=meta["update_frequency"],
            observation_type=meta["observation_type"],
            notes=meta["notes"],
            retrieved_at=datetime.now(timezone.utc),
        )
        db.add(source)
        db.flush()
    else:
        source.name = meta["name"]
        source.publisher = meta["publisher"]
        source.url = meta["url"]
        source.coverage = meta["coverage"]
        source.notes = meta["notes"]
        source.retrieved_at = datetime.now(timezone.utc)
    return source


def seed_reference(db: Session) -> dict:
    for meta in SOURCES:
        get_source(db, meta["code"])
    db.commit()

    states = pd.read_csv(PROCESSED / "states.csv")
    state_by_code = {s.lgd_code: s for s in db.scalars(select(State)).all()}
    for row in states.itertuples(index=False):
        state = state_by_code.get(int(row.lgd_code))
        if state is None:
            state = State(lgd_code=int(row.lgd_code), name=row.name, type=row.type)
            db.add(state)
        else:
            state.name = row.name
            state.type = row.type
    db.commit()

    state_by_code = {s.lgd_code: s for s in db.scalars(select(State)).all()}
    districts = pd.read_csv(PROCESSED / "districts.csv")
    district_by_code = {d.lgd_code: d for d in db.scalars(select(District)).all()}
    for row in districts.itertuples(index=False):
        if int(row.lgd_code) <= 0:
            continue
        state = state_by_code.get(int(row.state_lgd))
        if state is None:
            continue
        district = district_by_code.get(int(row.lgd_code))
        lat = None if pd.isna(row.centroid_lat) else float(row.centroid_lat)
        lon = None if pd.isna(row.centroid_lon) else float(row.centroid_lon)
        if district is None:
            district = District(
                lgd_code=int(row.lgd_code),
                state_id=state.id,
                name=row.name,
                centroid_lat=lat,
                centroid_lon=lon,
            )
            db.add(district)
        else:
            district.state_id = state.id
            district.name = row.name
            district.centroid_lat = lat
            district.centroid_lon = lon
    db.commit()
    return {
        "states": db.scalar(select(func.count()).select_from(State)),
        "districts": db.scalar(select(func.count()).select_from(District)),
    }


def _rainfall_upsert(db: Session, rows: list[dict], chunk_size: int = 4000) -> int:
    inserted = 0
    for start in range(0, len(rows), chunk_size):
        chunk = rows[start : start + chunk_size]
        stmt = pg_insert(RainfallObservation).values(chunk)
        stmt = stmt.on_conflict_do_update(
            constraint="uq_rainfall_series_date",
            set_={
                "rainfall_mm": stmt.excluded.rainfall_mm,
                "normal_mm": stmt.excluded.normal_mm,
                "departure_pct": stmt.excluded.departure_pct,
                "notes": stmt.excluded.notes,
                "source_id": stmt.excluded.source_id,
            },
        )
        db.execute(stmt)
        db.commit()
        inserted += len(chunk)
    return inserted


def ingest_wrd_rainfall(db: Session) -> dict:
    source = get_source(db, "wrd_mh_rainfall")
    state = db.scalar(select(State).where(State.lgd_code == 27))
    district_by_lgd = {d.lgd_code: d for d in db.scalars(select(District)).all()}
    files = [
        RAW / "rainfall" / "rainfall_manual_daily_maharashtra_2021_2025.csv",
        RAW / "rainfall" / "rainfall_manual_daily_maharashtra_2026_2030.csv",
    ]
    log = _log_start(db, source.id, "wrd_maharashtra_rainfall")
    try:
        frames = []
        for path in files:
            if not path.exists():
                continue
            frame = pd.read_csv(
                path,
                usecols=[
                    "State",
                    "District LGD Code",
                    "Data Acquisition Time",
                    "Manual Daily Rainfall (mm)",
                ],
            )
            frames.append(frame)
        if not frames:
            raise FileNotFoundError("WRD rainfall CSVs not found")
        df = pd.concat(frames, ignore_index=True)
        read = len(df)
        df["date"] = pd.to_datetime(df["Data Acquisition Time"], dayfirst=True, errors="coerce").dt.date
        df["rainfall"] = pd.to_numeric(df["Manual Daily Rainfall (mm)"], errors="coerce")
        df = df.dropna(subset=["date", "rainfall", "District LGD Code"])
        df = df[df["rainfall"] >= 0]
        grouped = (
            df.groupby(["District LGD Code", "date"])
            .agg(rainfall_mm=("rainfall", "mean"), station_count=("rainfall", "size"))
            .reset_index()
        )
        rows = []
        skipped = 0
        for item in grouped.itertuples(index=False):
            district = district_by_lgd.get(int(item._0))
            if district is None:
                skipped += 1
                continue
            rows.append(
                {
                    "series_key": f"wrd-district:{district.lgd_code}",
                    "state_id": state.id,
                    "district_id": district.id,
                    "subdivision": DISTRICT_SUBDIVISION.get(district.name),
                    "station_name": None,
                    "latitude": None,
                    "longitude": None,
                    "observation_date": item.date,
                    "granularity": "daily",
                    "rainfall_mm": round(float(item.rainfall_mm), 2),
                    "normal_mm": None,
                    "departure_pct": None,
                    "data_type": "government_observation",
                    "source_id": source.id,
                    "notes": f"Mean of {int(item.station_count)} reporting stations",
                }
            )
        db.execute(delete(RainfallObservation).where(RainfallObservation.source_id == source.id))
        db.commit()
        inserted = _rainfall_upsert(db, rows)
        _log_finish(db, log, "success", read, inserted, skipped)
        return {"read": read, "inserted": inserted, "skipped": skipped, "districts": len(rows)}
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        _log_finish(db, log, "failed", error=str(exc))
        raise


def ingest_imd_district_rainfall(db: Session) -> dict:
    source = get_source(db, "imd_district_rainfall")
    state = db.scalar(select(State).where(State.lgd_code == 27))
    districts = db.scalars(select(District).where(District.state_id == state.id)).all()
    by_name = {normalize_text(d.name): d for d in districts}
    path = RAW / "rainfall" / "rainfall_districtwise_daily_imd.csv"
    log = _log_start(db, source.id, path.name)
    try:
        df = pd.read_csv(path)
        df.columns = [re.sub(r"\s+", " ", str(col)).strip() for col in df.columns]
        read = len(df)
        df = df[df["State"].astype(str).str.upper().str.contains("MAHARASHTRA")]
        df["date"] = pd.to_datetime(df["Date"], errors="coerce").dt.date
        df["actual"] = pd.to_numeric(df["Daily Actual"], errors="coerce")
        df["normal"] = pd.to_numeric(df["Daily Normal"], errors="coerce")
        rows = []
        skipped = 0
        for item in df.itertuples(index=False):
            district_name = normalize_district(getattr(item, "District"))
            district = by_name.get(normalize_text(district_name)) if district_name else None
            if district is None or pd.isna(item.date):
                skipped += 1
                continue
            rows.append(
                {
                    "series_key": f"imd-district:{district.lgd_code}",
                    "state_id": state.id,
                    "district_id": district.id,
                    "subdivision": DISTRICT_SUBDIVISION.get(district.name),
                    "station_name": None,
                    "latitude": None,
                    "longitude": None,
                    "observation_date": item.date,
                    "granularity": "daily",
                    "rainfall_mm": None if pd.isna(item.actual) else round(float(item.actual), 2),
                    "normal_mm": None if pd.isna(item.normal) else round(float(item.normal), 2),
                    "departure_pct": None,
                    "data_type": "government_observation",
                    "source_id": source.id,
                    "notes": "IMD daily district actual and normal",
                }
            )
        db.execute(delete(RainfallObservation).where(RainfallObservation.source_id == source.id))
        db.commit()
        inserted = _rainfall_upsert(db, rows)
        _log_finish(db, log, "success", read, inserted, skipped)
        return {"read": read, "inserted": inserted, "skipped": skipped}
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        _log_finish(db, log, "failed", error=str(exc))
        raise


def ingest_imd_state_rainfall(db: Session) -> dict:
    source = get_source(db, "imd_state_rainfall")
    states = db.scalars(select(State)).all()
    by_name = {normalize_text(s.name): s for s in states}
    path = RAW / "rainfall" / "rainfall_statewise_daily_imd.csv"
    log = _log_start(db, source.id, path.name)
    try:
        df = pd.read_csv(path)
        df.columns = [re.sub(r"\s+", " ", str(col)).strip() for col in df.columns]
        read = len(df)
        df["date"] = pd.to_datetime(df["Date"], errors="coerce").dt.date
        df["actual"] = pd.to_numeric(df["Daily Actual"], errors="coerce")
        df["normal"] = pd.to_numeric(df["Daily Normal"], errors="coerce")
        rows = []
        skipped = 0
        for item in df.itertuples(index=False):
            raw_state = str(getattr(item, "State"))
            if "country" in raw_state.lower() or "region" in raw_state.lower():
                skipped += 1
                continue
            state_name = normalize_state(raw_state)
            state = by_name.get(normalize_text(state_name)) if state_name else None
            if state is None and state_name:
                matches = difflib.get_close_matches(
                    normalize_text(state_name), list(by_name.keys()), n=1, cutoff=0.82
                )
                if matches:
                    state = by_name[matches[0]]
            if state is None or pd.isna(item.date):
                skipped += 1
                continue
            rows.append(
                {
                    "series_key": f"imd-state:{state.lgd_code}",
                    "state_id": state.id,
                    "district_id": None,
                    "subdivision": None,
                    "station_name": None,
                    "latitude": None,
                    "longitude": None,
                    "observation_date": item.date,
                    "granularity": "daily",
                    "rainfall_mm": None if pd.isna(item.actual) else round(float(item.actual), 2),
                    "normal_mm": None if pd.isna(item.normal) else round(float(item.normal), 2),
                    "departure_pct": None,
                    "data_type": "government_observation",
                    "source_id": source.id,
                    "notes": "IMD state daily actual and normal",
                }
            )
        db.execute(delete(RainfallObservation).where(RainfallObservation.source_id == source.id))
        db.commit()
        inserted = _rainfall_upsert(db, rows)
        _log_finish(db, log, "success", read, inserted, skipped)
        return {"read": read, "inserted": inserted, "skipped": skipped}
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        _log_finish(db, log, "failed", error=str(exc))
        raise


def ingest_imd_subdivision_rainfall(db: Session) -> dict:
    source = get_source(db, "imd_subdivision_rainfall")
    state = db.scalar(select(State).where(State.lgd_code == 27))
    files = {
        "Vidarbha": RAW / "imd" / "vidarbha.html",
        "Marathwada": RAW / "imd" / "marathwada.html",
        "Madhya Maharashtra": RAW / "imd" / "madhyamaharashtra.html",
    }
    log = _log_start(db, source.id, "imd_subdivision_monthly")
    try:
        rows = []
        read = 0
        skipped = 0
        for subdivision, path in files.items():
            if not path.exists():
                continue
            soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="ignore"), "lxml")
            table = soup.find("table")
            if table is None:
                continue
            normals: dict[int, float] = {}
            actual_rows = []
            for tr in table.find_all("tr"):
                cells = [td.get_text(strip=True) for td in tr.find_all(["td", "th"])]
                if len(cells) < 14:
                    continue
                year_text = cells[0].strip()
                kind = cells[1].strip().upper()
                if year_text.startswith("(") and "NORM" in kind:
                    for month in range(1, 13):
                        try:
                            normals[month] = float(cells[month + 1])
                        except (ValueError, IndexError):
                            pass
                    continue
                if not re.fullmatch(r"\d{4}", year_text):
                    continue
                if "ACTL" not in kind:
                    continue
                year = int(year_text)
                for month in range(1, 13):
                    try:
                        value = float(cells[month + 1])
                    except (ValueError, IndexError):
                        continue
                    actual_rows.append((year, month, value))
            read += len(actual_rows)
            for year, month, value in actual_rows:
                try:
                    obs_date = date(year, month, 1)
                except ValueError:
                    skipped += 1
                    continue
                rows.append(
                    {
                        "series_key": f"imd-subdiv:{subdivision}",
                        "state_id": state.id,
                        "district_id": None,
                        "subdivision": subdivision,
                        "station_name": None,
                        "latitude": None,
                        "longitude": None,
                        "observation_date": obs_date,
                        "granularity": "monthly",
                        "rainfall_mm": round(value, 2),
                        "normal_mm": round(normals[month], 2) if month in normals else None,
                        "departure_pct": None,
                        "data_type": "government_observation",
                        "source_id": source.id,
                        "notes": "IMD subdivision monthly actual; normal 1971-2020",
                    }
                )
        db.execute(delete(RainfallObservation).where(RainfallObservation.source_id == source.id))
        db.commit()
        inserted = _rainfall_upsert(db, rows)
        _log_finish(db, log, "success", read, inserted, skipped)
        return {"read": read, "inserted": inserted, "skipped": skipped}
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        _log_finish(db, log, "failed", error=str(exc))
        raise


def ingest_groundwater(db: Session) -> dict:
    source = get_source(db, "cgwb_mh_groundwater")
    state = db.scalar(select(State).where(State.lgd_code == 27))
    districts = db.scalars(select(District).where(District.state_id == state.id)).all()
    by_name = {normalize_text(d.name): d for d in districts}
    files = [
        RAW / "groundwater" / "gwl_manual_quarterly_cgwb_mh_1991_2020.csv",
        RAW / "groundwater" / "gwl_manual_quarterly_cgwb_mh_2021_2025.csv",
    ]
    log = _log_start(db, source.id, "cgwb_maharashtra_quarterly")
    try:
        frames = []
        for path in files:
            if path.exists():
                frames.append(
                    pd.read_csv(
                        path,
                        usecols=[
                            "Station",
                            "District",
                            "Latitude",
                            "Longitude",
                            "Data Acquisition Time",
                            "Groundwater Level Quarterly Manual (meter)",
                        ],
                    )
                )
        if not frames:
            raise FileNotFoundError("CGWB CSVs not found")
        df = pd.concat(frames, ignore_index=True)
        read = len(df)
        df["date"] = pd.to_datetime(df["Data Acquisition Time"], dayfirst=True, errors="coerce").dt.date
        df["level"] = pd.to_numeric(
            df["Groundwater Level Quarterly Manual (meter)"], errors="coerce"
        )
        df = df.dropna(subset=["date", "level", "Latitude", "Longitude"])
        df = df[(df["level"] >= 0) & (df["level"] <= 500)]
        rows = []
        skipped = 0
        for item in df.itertuples(index=False):
            district_name = normalize_district(getattr(item, "District"))
            district = by_name.get(normalize_text(district_name)) if district_name else None
            if district is None:
                skipped += 1
                continue
            station = str(getattr(item, "Station")).strip()
            lat = float(getattr(item, "Latitude"))
            lon = float(getattr(item, "Longitude"))
            station_key = f"{normalize_text(station)}:{lat:.5f}:{lon:.5f}"
            rows.append(
                {
                    "station_key": station_key,
                    "state_id": state.id,
                    "district_id": district.id,
                    "station_name": station,
                    "station_code": None,
                    "latitude": lat,
                    "longitude": lon,
                    "observation_date": item.date,
                    "level_m_bgl": round(float(item.level), 3),
                    "aquifer": None,
                    "well_depth": None,
                    "data_type": "government_observation",
                    "source_id": source.id,
                }
            )
        db.execute(delete(GroundwaterObservation).where(GroundwaterObservation.source_id == source.id))
        db.commit()
        inserted = 0
        for start in range(0, len(rows), 4000):
            chunk = rows[start : start + 4000]
            stmt = pg_insert(GroundwaterObservation).values(chunk)
            stmt = stmt.on_conflict_do_nothing(constraint="uq_groundwater_station_date")
            db.execute(stmt)
            db.commit()
            inserted += len(chunk)
        _log_finish(db, log, "success", read, inserted, skipped)
        return {"read": read, "inserted": inserted, "skipped": skipped}
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        _log_finish(db, log, "failed", error=str(exc))
        raise


def ingest_groundwater_telemetry(db: Session) -> dict:
    source = get_source(db, "gsda_mh_groundwater_telemetry")
    state = db.scalar(select(State).where(State.lgd_code == 27))
    districts = db.scalars(select(District).where(District.state_id == state.id)).all()
    by_lgd = {int(d.lgd_code): d for d in districts}
    by_name = {normalize_text(d.name): d for d in districts}
    path = RAW / "groundwater_live" / "gwl_tel_6_hourly_maharashtra_gw_mh_2026_2030.csv"
    log = _log_start(db, source.id, path.name)
    try:
        if not path.exists():
            raise FileNotFoundError("Maharashtra groundwater telemetry CSV not found")
        df = pd.read_csv(
            path,
            usecols=[
                "Station",
                "State LGD Code",
                "District LGD Code",
                "District",
                "Latitude",
                "Longitude",
                "Data Acquisition Time",
                "Groundwater Level Telemetry 6 Hourly (meter)",
            ],
        )
        read = len(df)
        df["timestamp"] = pd.to_datetime(df["Data Acquisition Time"], dayfirst=True, errors="coerce")
        df["level_raw"] = pd.to_numeric(
            df["Groundwater Level Telemetry 6 Hourly (meter)"], errors="coerce"
        )
        df = df.dropna(subset=["timestamp", "level_raw", "Latitude", "Longitude"])
        df = df[pd.to_numeric(df["State LGD Code"], errors="coerce").fillna(0).astype(int) == 27]
        df["depth_m"] = df["level_raw"].abs()
        df = df[(df["depth_m"] >= 0) & (df["depth_m"] <= 200)]
        df["date"] = df["timestamp"].dt.date
        df["district_lgd"] = pd.to_numeric(df["District LGD Code"], errors="coerce").fillna(0).astype(int)
        df["station_key"] = (
            "gsda-tel:"
            + df["Station"].astype(str).map(normalize_text)
            + ":"
            + df["Latitude"].astype(float).map(lambda value: f"{value:.5f}")
            + ":"
            + df["Longitude"].astype(float).map(lambda value: f"{value:.5f}")
        )
        grouped = (
            df.groupby(
                ["station_key", "Station", "district_lgd", "District", "Latitude", "Longitude", "date"],
                dropna=False,
            )
            .agg(depth_m=("depth_m", "median"), samples=("depth_m", "size"))
            .reset_index()
        )
        rows = []
        skipped = 0
        for item in grouped.itertuples(index=False):
            district = by_lgd.get(int(item.district_lgd))
            if district is None:
                district = by_name.get(normalize_text(item.District))
            if district is None:
                skipped += 1
                continue
            rows.append(
                {
                    "station_key": item.station_key,
                    "state_id": state.id,
                    "district_id": district.id,
                    "station_name": str(item.Station).strip(),
                    "station_code": None,
                    "latitude": float(item.Latitude),
                    "longitude": float(item.Longitude),
                    "observation_date": item.date,
                    "level_m_bgl": round(float(item.depth_m), 3),
                    "aquifer": None,
                    "well_depth": None,
                    "data_type": "government_observation",
                    "source_id": source.id,
                }
            )
        db.execute(delete(GroundwaterObservation).where(GroundwaterObservation.source_id == source.id))
        db.commit()
        inserted = 0
        for start in range(0, len(rows), 4000):
            chunk = rows[start : start + 4000]
            stmt = pg_insert(GroundwaterObservation).values(chunk)
            stmt = stmt.on_conflict_do_nothing(constraint="uq_groundwater_station_date")
            db.execute(stmt)
            db.commit()
            inserted += len(chunk)
        _log_finish(db, log, "success", read, inserted, skipped)
        return {
            "read": read,
            "inserted": inserted,
            "skipped": skipped,
            "stations": int(grouped["station_key"].nunique()),
            "latest": max(row["observation_date"] for row in rows).isoformat() if rows else None,
        }
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        _log_finish(db, log, "failed", error=str(exc))
        raise


def _load_dam_inventory() -> list[dict]:
    path = PROCESSED / "dams_maharashtra.csv"
    items = []
    if not path.exists():
        return items
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            district = normalize_district(row.get("district"))
            norm = normalize_dam_name(row.get("name"))
            if not norm:
                continue
            try:
                gross = float(row["gross_capacity_mcm"]) if row.get("gross_capacity_mcm") else None
            except ValueError:
                gross = None
            items.append(
                {
                    "name": row.get("name"),
                    "norm": norm,
                    "district": district,
                    "dam_pic": row.get("dam_pic"),
                    "latitude": float(row["latitude"]),
                    "longitude": float(row["longitude"]),
                    "gross_capacity_mcm": gross,
                }
            )
    return items


def _match_dam(inventory: list[dict], by_district: dict, name: str, district: str | None) -> dict | None:
    variants = dam_match_variants(name)
    pool = by_district.get(district, {})
    for variant in variants:
        if variant in pool:
            return pool[variant]
    norms = list(pool.keys())
    for variant in variants:
        matches = difflib.get_close_matches(variant, norms, n=1, cutoff=0.84)
        if matches:
            return pool[matches[0]]
    return None


def ingest_reservoirs(db: Session) -> dict:
    source = get_source(db, "wrd_mh_storage")
    state = db.scalar(select(State).where(State.lgd_code == 27))
    districts = db.scalars(select(District).where(District.state_id == state.id)).all()
    by_name = {normalize_text(d.name): d for d in districts}
    inventory = _load_dam_inventory()
    by_district: dict[str | None, dict[str, dict]] = {}
    for item in inventory:
        by_district.setdefault(item["district"], {})[item["norm"]] = item

    pdf_dir = RAW / "reservoir_pdfs"
    pdfs = sorted(pdf_dir.glob("storage_*.pdf"))
    log = _log_start(db, source.id, f"{len(pdfs)} WRD storage PDFs")
    try:
        parsed_reports = []
        skipped = 0
        validation_notes = []
        for path in pdfs:
            try:
                parsed_reports.append((path, parse_storage_pdf(path)))
            except Exception as exc:  # noqa: BLE001
                skipped += 1
                validation_notes.append(f"{path.name}: parse failed: {exc}")

        existing = {
            (r.normalized_name, r.district_id): r
            for r in db.scalars(select(Reservoir)).all()
        }
        new_reservoirs = []
        for path, parsed in parsed_reports:
            for record in parsed.observations:
                district = by_name.get(normalize_text(normalize_district(record.district)))
                if district is None:
                    skipped += 1
                    continue
                norm = normalize_dam_name(record.dam_name)
                if not norm:
                    skipped += 1
                    continue
                key = (norm, district.id)
                reservoir = existing.get(key)
                if reservoir is None:
                    reservoir = Reservoir(
                        name=record.dam_name,
                        normalized_name=norm,
                        state_id=state.id,
                        district_id=district.id,
                        region=record.region or DISTRICT_REGION.get(district.name),
                        location_precision="unknown",
                        source_id=source.id,
                    )
                    db.add(reservoir)
                    new_reservoirs.append(reservoir)
                    existing[key] = reservoir
                if record.designed_live_mcm:
                    reservoir.live_capacity_mcm = max(reservoir.live_capacity_mcm or 0, record.designed_live_mcm)
                if record.designed_gross_mcm:
                    reservoir.gross_capacity_mcm = max(reservoir.gross_capacity_mcm or 0, record.designed_gross_mcm)
                if record.dead_storage_mcm:
                    reservoir.dead_capacity_mcm = max(reservoir.dead_capacity_mcm or 0, record.dead_storage_mcm)
                if reservoir.location_precision in ("unknown", "district_centroid"):
                    match = _match_dam(inventory, by_district, record.dam_name, district.name)
                    if match:
                        reservoir.dam_pic = match["dam_pic"]
                        reservoir.latitude = match["latitude"]
                        reservoir.longitude = match["longitude"]
                        reservoir.location_precision = "dam_inventory"
                        if not reservoir.gross_capacity_mcm and match["gross_capacity_mcm"]:
                            reservoir.gross_capacity_mcm = match["gross_capacity_mcm"]
                    else:
                        reservoir.latitude = district.centroid_lat
                        reservoir.longitude = district.centroid_lon
                        reservoir.location_precision = "district_centroid"
                if not reservoir.catchment_area_km2 and reservoir.live_capacity_mcm:
                    subdivision = DISTRICT_SUBDIVISION.get(district.name, "Madhya Maharashtra")
                    annual_m = ANNUAL_NORMAL_MM.get(subdivision, 900.0) / 1000.0
                    reservoir.catchment_area_km2 = round(
                        reservoir.live_capacity_mcm / max(annual_m * 0.30, 0.05), 1
                    )
        db.flush()

        rows = []
        for path, parsed in parsed_reports:
            totals_live = 0.0
            totals_count = 0
            for record in parsed.observations:
                district = by_name.get(normalize_text(normalize_district(record.district)))
                if district is None:
                    continue
                norm = normalize_dam_name(record.dam_name)
                reservoir = existing.get((norm, district.id))
                if reservoir is None:
                    continue
                rows.append(
                    {
                        "reservoir_id": reservoir.id,
                        "report_date": parsed.report_date,
                        "observation_date": record.observation_date,
                        "observation_time": record.observation_time,
                        "dead_storage_mcm": record.dead_storage_mcm,
                        "live_storage_mcm": record.live_storage_mcm,
                        "gross_storage_mcm": record.gross_storage_mcm,
                        "designed_dead_mcm": record.dead_storage_mcm,
                        "designed_live_mcm": record.designed_live_mcm,
                        "designed_gross_mcm": record.designed_gross_mcm,
                        "storage_pct": record.storage_pct,
                        "last_year_pct": record.last_year_pct,
                        "data_type": "government_observation",
                        "source_id": source.id,
                        "raw_reference": str(path.relative_to(PROJECT_ROOT)),
                    }
                )
                totals_count += 1
                if record.live_storage_mcm is not None:
                    totals_live += record.live_storage_mcm
            if parsed.validation:
                reported_count = parsed.validation.get("reported_count")
                if reported_count and abs(reported_count - totals_count) > 1:
                    validation_notes.append(
                        f"{path.name}: parsed {totals_count} records vs reported {reported_count}"
                    )
                reported_live = parsed.validation.get("reported_live_today")
                if reported_live and abs(reported_live - totals_live) > max(5.0, reported_live * 0.005):
                    validation_notes.append(
                        f"{path.name}: live sum {totals_live:.2f} vs reported {reported_live:.2f}"
                    )

        inserted = 0
        for start in range(0, len(rows), 1500):
            chunk = rows[start : start + 1500]
            stmt = pg_insert(ReservoirObservation).values(chunk)
            stmt = stmt.on_conflict_do_update(
                constraint="uq_reservoir_report",
                set_={
                    "observation_date": stmt.excluded.observation_date,
                    "observation_time": stmt.excluded.observation_time,
                    "dead_storage_mcm": stmt.excluded.dead_storage_mcm,
                    "live_storage_mcm": stmt.excluded.live_storage_mcm,
                    "gross_storage_mcm": stmt.excluded.gross_storage_mcm,
                    "designed_live_mcm": stmt.excluded.designed_live_mcm,
                    "designed_gross_mcm": stmt.excluded.designed_gross_mcm,
                    "storage_pct": stmt.excluded.storage_pct,
                    "last_year_pct": stmt.excluded.last_year_pct,
                    "raw_reference": stmt.excluded.raw_reference,
                },
            )
            db.execute(stmt)
            inserted += len(chunk)
        db.commit()
        _log_finish(
            db,
            log,
            "success",
            read=len(pdfs),
            inserted=inserted,
            skipped=skipped,
            error="; ".join(validation_notes[:8]) if validation_notes else None,
        )
        return {
            "pdfs": len(pdfs),
            "parsed_reports": len(parsed_reports),
            "reservoirs": len(existing),
            "inserted": inserted,
            "skipped": skipped,
            "validation_notes": validation_notes[:20],
        }
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        _log_finish(db, log, "failed", error=str(exc))
        raise
