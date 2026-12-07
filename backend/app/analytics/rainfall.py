"""Rainfall analytics over government observation tables."""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.analytics.risk import rainfall_score
from app.models import District, RainfallObservation, State

SUBDIVISIONS = ["Vidarbha", "Marathwada", "Madhya Maharashtra"]


def subdivision_monthly(db: Session, subdivision: str, start_year: int | None = None) -> list[dict]:
    stmt = select(
        RainfallObservation.observation_date,
        RainfallObservation.rainfall_mm,
        RainfallObservation.normal_mm,
    ).where(
        RainfallObservation.series_key == f"imd-subdiv:{subdivision}",
        RainfallObservation.granularity == "monthly",
    )
    if start_year:
        stmt = stmt.where(RainfallObservation.observation_date >= date(start_year, 1, 1))
    rows = db.execute(stmt.order_by(RainfallObservation.observation_date)).all()
    result = []
    for obs_date, actual, normal in rows:
        departure = None
        if actual is not None and normal:
            departure = round((actual - normal) / normal * 100.0, 1)
        result.append(
            {
                "date": obs_date.isoformat(),
                "year": obs_date.year,
                "month": obs_date.month,
                "actual_mm": round(actual, 1) if actual is not None else None,
                "normal_mm": round(normal, 1) if normal is not None else None,
                "departure_pct": departure,
            }
        )
    return result


def subdivision_annual(db: Session, subdivision: str) -> list[dict]:
    rows = db.execute(
        select(
            func.extract("year", RainfallObservation.observation_date).label("year"),
            func.sum(RainfallObservation.rainfall_mm),
            func.sum(RainfallObservation.normal_mm),
            func.count(),
        )
        .where(
            RainfallObservation.series_key == f"imd-subdiv:{subdivision}",
            RainfallObservation.granularity == "monthly",
        )
        .group_by("year")
        .order_by("year")
    ).all()
    result = []
    for year, actual, normal, count in rows:
        if actual is None:
            continue
        result.append(
            {
                "year": int(year),
                "actual_mm": round(float(actual), 1),
                "normal_mm": round(float(normal), 1) if normal else None,
                "months": int(count),
                "partial": int(count) < 12,
            }
        )
    return result


def district_current(db: Session, district_id: int, as_of: date | None = None, days: int = 90) -> dict:
    if as_of is None:
        as_of = db.scalar(
            select(func.max(RainfallObservation.observation_date)).where(
                RainfallObservation.district_id == district_id,
                RainfallObservation.series_key.like("imd-district:%"),
            )
        )
    if as_of is None:
        return {"available": False}
    start = as_of - timedelta(days=days)
    actual, normal = db.execute(
        select(func.sum(RainfallObservation.rainfall_mm), func.sum(RainfallObservation.normal_mm)).where(
            RainfallObservation.district_id == district_id,
            RainfallObservation.series_key.like("imd-district:%"),
            RainfallObservation.observation_date >= start,
            RainfallObservation.observation_date <= as_of,
        )
    ).one()
    if actual is None or not normal:
        return {"available": False, "as_of": as_of.isoformat()}
    departure = (float(actual) - float(normal)) / float(normal) * 100.0
    daily = db.execute(
        select(
            RainfallObservation.observation_date,
            RainfallObservation.rainfall_mm,
            RainfallObservation.normal_mm,
        )
        .where(
            RainfallObservation.district_id == district_id,
            RainfallObservation.series_key.like("imd-district:%"),
            RainfallObservation.observation_date >= start,
            RainfallObservation.observation_date <= as_of,
        )
        .order_by(RainfallObservation.observation_date)
    ).all()
    return {
        "available": True,
        "as_of": as_of.isoformat(),
        "window_days": days,
        "actual_mm": round(float(actual), 1),
        "normal_mm": round(float(normal), 1),
        "departure_pct": round(departure, 1),
        "score": round(rainfall_score(departure), 1),
        "daily": [
            {
                "date": obs_date.isoformat(),
                "actual_mm": round(float(act), 1) if act is not None else None,
                "normal_mm": round(float(norm), 1) if norm is not None else None,
            }
            for obs_date, act, norm in daily
        ],
    }


def district_monthly(db: Session, district_id: int, months: int = 36) -> list[dict]:
    start = date.today() - timedelta(days=31 * months)
    rows = db.execute(
        select(
            func.date_trunc("month", RainfallObservation.observation_date).label("month"),
            func.sum(RainfallObservation.rainfall_mm),
            func.sum(RainfallObservation.normal_mm),
            func.string_agg(RainfallObservation.series_key, ","),
        )
        .where(
            RainfallObservation.district_id == district_id,
            RainfallObservation.granularity == "daily",
            RainfallObservation.observation_date >= start,
        )
        .group_by("month")
        .order_by("month")
    ).all()
    result = []
    for month, actual, normal, keys in rows:
        result.append(
            {
                "month": month.date().isoformat(),
                "actual_mm": round(float(actual), 1) if actual is not None else None,
                "normal_mm": round(float(normal), 1) if normal is not None else None,
                "source": "IMD" if keys and "imd-district" in keys else "WRD stations",
            }
        )
    return result


def district_map(db: Session, as_of: date | None = None, days: int = 90) -> dict:
    mh = db.scalar(select(State).where(State.lgd_code == 27))
    if as_of is None:
        as_of = db.scalar(
            select(func.max(RainfallObservation.observation_date)).where(
                RainfallObservation.series_key.like("imd-district:%")
            )
        )
    start = as_of - timedelta(days=days)
    rows = db.execute(
        select(
            District.id,
            District.lgd_code,
            District.name,
            func.sum(RainfallObservation.rainfall_mm),
            func.sum(RainfallObservation.normal_mm),
        )
        .join(RainfallObservation, RainfallObservation.district_id == District.id)
        .where(
            District.state_id == mh.id,
            RainfallObservation.series_key.like("imd-district:%"),
            RainfallObservation.observation_date >= start,
            RainfallObservation.observation_date <= as_of,
        )
        .group_by(District.id, District.lgd_code, District.name)
        .order_by(District.name)
    ).all()
    result = []
    for district_id, lgd, name, actual, normal in rows:
        departure = None
        if actual is not None and normal:
            departure = round((float(actual) - float(normal)) / float(normal) * 100.0, 1)
        result.append(
            {
                "district_id": district_id,
                "district_lgd": lgd,
                "district": name,
                "actual_mm": round(float(actual), 1) if actual is not None else None,
                "normal_mm": round(float(normal), 1) if normal is not None else None,
                "departure_pct": departure,
                "score": round(rainfall_score(departure), 1) if departure is not None else None,
            }
        )
    return {"as_of": as_of.isoformat(), "window_days": days, "districts": result}


def state_stress(db: Session, as_of: date | None = None, days: int = 90) -> dict:
    if as_of is None:
        as_of = db.scalar(
            select(func.max(RainfallObservation.observation_date)).where(
                RainfallObservation.series_key.like("imd-state:%")
            )
        )
    start = as_of - timedelta(days=days)
    rows = db.execute(
        select(
            State.id,
            State.lgd_code,
            State.name,
            func.sum(RainfallObservation.rainfall_mm),
            func.sum(RainfallObservation.normal_mm),
        )
        .join(RainfallObservation, RainfallObservation.state_id == State.id)
        .where(
            RainfallObservation.series_key.like("imd-state:%"),
            RainfallObservation.district_id.is_(None),
            RainfallObservation.observation_date >= start,
            RainfallObservation.observation_date <= as_of,
        )
        .group_by(State.id, State.lgd_code, State.name)
        .order_by(State.name)
    ).all()
    result = []
    for state_id, lgd, name, actual, normal in rows:
        departure = None
        score = None
        if actual is not None and normal:
            departure = round((float(actual) - float(normal)) / float(normal) * 100.0, 1)
            score = round(rainfall_score(departure), 1)
        result.append(
            {
                "state_id": state_id,
                "state_lgd": lgd,
                "state": name,
                "actual_mm": round(float(actual), 1) if actual is not None else None,
                "normal_mm": round(float(normal), 1) if normal is not None else None,
                "departure_pct": departure,
                "rainfall_stress_score": score,
            }
        )
    return {"as_of": as_of.isoformat(), "window_days": days, "states": result}
