"""Reservoir monitoring analytics."""

from __future__ import annotations

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import District, Reservoir, ReservoirObservation, State


def _latest_subquery():
    return (
        select(
            ReservoirObservation.reservoir_id,
            func.max(ReservoirObservation.report_date).label("max_date"),
        )
        .group_by(ReservoirObservation.reservoir_id)
        .subquery()
    )


def latest_reservoirs(
    db: Session,
    district_id: int | None = None,
    region: str | None = None,
    search: str | None = None,
    limit: int = 500,
) -> list[dict]:
    latest = _latest_subquery()
    stmt = (
        select(Reservoir, ReservoirObservation, District.name)
        .join(ReservoirObservation, ReservoirObservation.reservoir_id == Reservoir.id)
        .join(latest, ReservoirObservation.reservoir_id == latest.c.reservoir_id)
        .join(District, District.id == Reservoir.district_id)
        .where(ReservoirObservation.report_date == latest.c.max_date)
    )
    if district_id:
        stmt = stmt.where(Reservoir.district_id == district_id)
    if region:
        stmt = stmt.where(Reservoir.region == region)
    if search:
        stmt = stmt.where(Reservoir.name.ilike(f"%{search}%"))
    rows = db.execute(stmt.order_by(Reservoir.name).limit(limit)).all()
    result = []
    for reservoir, obs, district_name in rows:
        result.append(
            {
                "id": reservoir.id,
                "name": reservoir.name,
                "district_id": reservoir.district_id,
                "district": district_name,
                "region": reservoir.region,
                "latitude": reservoir.latitude,
                "longitude": reservoir.longitude,
                "location_precision": reservoir.location_precision,
                "live_capacity_mcm": round(reservoir.live_capacity_mcm, 2)
                if reservoir.live_capacity_mcm
                else None,
                "gross_capacity_mcm": round(reservoir.gross_capacity_mcm, 2)
                if reservoir.gross_capacity_mcm
                else None,
                "catchment_area_km2": reservoir.catchment_area_km2,
                "report_date": obs.report_date.isoformat(),
                "observation_date": obs.observation_date.isoformat() if obs.observation_date else None,
                "live_storage_mcm": round(obs.live_storage_mcm, 2) if obs.live_storage_mcm is not None else None,
                "designed_live_mcm": round(obs.designed_live_mcm, 2)
                if obs.designed_live_mcm is not None
                else None,
                "storage_pct": round(obs.storage_pct, 1) if obs.storage_pct is not None else None,
                "last_year_pct": round(obs.last_year_pct, 1) if obs.last_year_pct is not None else None,
                "source": "Maharashtra WRD Daily Storage Report",
            }
        )
    return result


def state_storage_summary(db: Session) -> dict:
    latest = _latest_subquery()
    rows = db.execute(
        select(Reservoir, ReservoirObservation, District.name)
        .join(ReservoirObservation, ReservoirObservation.reservoir_id == Reservoir.id)
        .join(latest, ReservoirObservation.reservoir_id == latest.c.reservoir_id)
        .join(District, District.id == Reservoir.district_id)
        .where(ReservoirObservation.report_date == latest.c.max_date)
    ).all()
    if not rows:
        return {"available": False}
    total_live = sum(obs.live_storage_mcm or 0 for _res, obs, _d in rows)
    total_designed = sum(obs.designed_live_mcm or 0 for _res, obs, _d in rows)
    report_dates = [obs.report_date for _res, obs, _d in rows]
    regions: dict[str, dict] = {}
    for reservoir, obs, district_name in rows:
        key = reservoir.region or "Other"
        bucket = regions.setdefault(
            key, {"region": key, "live_storage_mcm": 0.0, "designed_live_mcm": 0.0, "reservoirs": 0}
        )
        bucket["live_storage_mcm"] += obs.live_storage_mcm or 0
        bucket["designed_live_mcm"] += obs.designed_live_mcm or 0
        bucket["reservoirs"] += 1
    for bucket in regions.values():
        bucket["storage_pct"] = (
            round(bucket["live_storage_mcm"] / bucket["designed_live_mcm"] * 100, 1)
            if bucket["designed_live_mcm"]
            else None
        )
        bucket["live_storage_mcm"] = round(bucket["live_storage_mcm"], 1)
        bucket["designed_live_mcm"] = round(bucket["designed_live_mcm"], 1)
    return {
        "available": True,
        "as_of": max(report_dates).isoformat(),
        "latest_report_date": max(report_dates).isoformat(),
        "earliest_observation_date": min(obs.observation_date for _r, obs, _d in rows if obs.observation_date).isoformat()
        if any(obs.observation_date for _r, obs, _d in rows)
        else None,
        "reservoirs": len(rows),
        "live_storage_mcm": round(total_live, 1),
        "designed_live_mcm": round(total_designed, 1),
        "storage_pct": round(total_live / total_designed * 100, 1) if total_designed else None,
        "regions": sorted(regions.values(), key=lambda item: item["region"] or ""),
        "source": "Maharashtra WRD Daily Storage Report",
    }


def storage_trend(db: Session, reservoir_id: int | None = None, days: int = 365) -> list[dict]:
    stmt = select(
        ReservoirObservation.report_date,
        func.sum(ReservoirObservation.live_storage_mcm),
        func.sum(ReservoirObservation.designed_live_mcm),
        func.avg(ReservoirObservation.storage_pct),
        func.count(),
    )
    if reservoir_id:
        stmt = stmt.where(ReservoirObservation.reservoir_id == reservoir_id)
    rows = db.execute(
        stmt.group_by(ReservoirObservation.report_date).order_by(ReservoirObservation.report_date)
    ).all()
    result = []
    for report_date, live, designed, pct, count in rows:
        result.append(
            {
                "date": report_date.isoformat(),
                "live_storage_mcm": round(float(live), 1) if live is not None else None,
                "designed_live_mcm": round(float(designed), 1) if designed is not None else None,
                "storage_pct": round(float(pct), 1) if pct is not None else None,
                "reservoirs": int(count),
            }
        )
    return result


def reservoir_detail(db: Session, reservoir_id: int) -> dict | None:
    row = db.execute(
        select(Reservoir, District.name)
        .join(District, District.id == Reservoir.district_id)
        .where(Reservoir.id == reservoir_id)
    ).one_or_none()
    if row is None:
        return None
    reservoir, district_name = row
    observations = db.execute(
        select(ReservoirObservation)
        .where(ReservoirObservation.reservoir_id == reservoir_id)
        .order_by(ReservoirObservation.report_date)
    ).scalars().all()
    return {
        "id": reservoir.id,
        "name": reservoir.name,
        "district": district_name,
        "region": reservoir.region,
        "latitude": reservoir.latitude,
        "longitude": reservoir.longitude,
        "location_precision": reservoir.location_precision,
        "live_capacity_mcm": reservoir.live_capacity_mcm,
        "gross_capacity_mcm": reservoir.gross_capacity_mcm,
        "catchment_area_km2": reservoir.catchment_area_km2,
        "avg_depth_m": reservoir.avg_depth_m,
        "observations": [
            {
                "report_date": obs.report_date.isoformat(),
                "observation_date": obs.observation_date.isoformat() if obs.observation_date else None,
                "live_storage_mcm": obs.live_storage_mcm,
                "designed_live_mcm": obs.designed_live_mcm,
                "storage_pct": obs.storage_pct,
                "last_year_pct": obs.last_year_pct,
                "raw_reference": obs.raw_reference,
            }
            for obs in observations
        ],
    }


def district_storage_ranking(db: Session) -> list[dict]:
    latest = _latest_subquery()
    rows = db.execute(
        select(
            District.id,
            District.name,
            func.sum(ReservoirObservation.live_storage_mcm),
            func.sum(ReservoirObservation.designed_live_mcm),
            func.count(),
        )
        .join(Reservoir, Reservoir.district_id == District.id)
        .join(ReservoirObservation, ReservoirObservation.reservoir_id == Reservoir.id)
        .join(latest, ReservoirObservation.reservoir_id == latest.c.reservoir_id)
        .where(ReservoirObservation.report_date == latest.c.max_date)
        .group_by(District.id, District.name)
    ).all()
    result = []
    for district_id, name, live, designed, count in rows:
        result.append(
            {
                "district_id": district_id,
                "district": name,
                "live_storage_mcm": round(float(live), 1) if live else 0.0,
                "designed_live_mcm": round(float(designed), 1) if designed else 0.0,
                "storage_pct": round(float(live) / float(designed) * 100, 1) if designed else None,
                "reservoirs": int(count),
            }
        )
    return sorted(result, key=lambda item: item["storage_pct"] if item["storage_pct"] is not None else 101)
