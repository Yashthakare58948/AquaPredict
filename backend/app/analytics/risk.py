"""Water scarcity risk index for Maharashtra districts.

Methodology v1.0:
  rainfall departure 40% + reservoir storage deficit 35% + groundwater 25%.
  Weights are re-normalised when an indicator is unavailable. A completeness
  below 50% is reported as "Insufficient data" instead of a misleading score.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

import numpy as np
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import (
    District,
    DroughtIndicator,
    GroundwaterObservation,
    RainfallObservation,
    Reservoir,
    ReservoirObservation,
    State,
)

WEIGHTS = {"rainfall": 0.40, "reservoir": 0.35, "groundwater": 0.25}
CATEGORIES = [(25, "Low"), (50, "Moderate"), (75, "High"), (100, "Severe")]
METHOD_VERSION = settings.risk_method_version


def rainfall_score(departure_pct: float) -> float:
    dep = float(departure_pct)
    if dep >= 20:
        return max(0.0, 25.0 - (dep - 20.0) * 0.5)
    if dep >= 0:
        return 25.0 - dep * 1.25
    if dep >= -20:
        return 25.0 + (-dep) * 1.25
    if dep >= -40:
        return 50.0 + (-dep - 20.0) * 1.25
    if dep >= -60:
        return 75.0 + (-dep - 40.0) * 1.25
    return 100.0


def category_for(score: float | None, completeness: float) -> str:
    if score is None or completeness < 0.5:
        return "Insufficient data"
    for upper, label in CATEGORIES:
        if score < upper:
            return label
    return "Severe"


def _district_rainfall(db: Session, district_id: int, as_of: date, days: int = 90):
    start = as_of - timedelta(days=days)
    row = db.execute(
        select(func.sum(RainfallObservation.rainfall_mm), func.sum(RainfallObservation.normal_mm))
        .where(
            RainfallObservation.district_id == district_id,
            RainfallObservation.granularity == "daily",
            RainfallObservation.observation_date >= start,
            RainfallObservation.observation_date <= as_of,
            RainfallObservation.series_key.like("imd-district:%"),
        )
    ).one()
    actual, normal = row
    if actual is None or normal is None or normal <= 0:
        return None
    departure = (actual - normal) / normal * 100.0
    return {
        "actual_mm": round(float(actual), 2),
        "normal_mm": round(float(normal), 2),
        "departure_pct": round(departure, 2),
        "window_days": days,
        "start": str(start),
        "end": str(as_of),
    }


def _district_reservoir(db: Session, district_id: int):
    latest = (
        select(
            ReservoirObservation.reservoir_id,
            func.max(ReservoirObservation.report_date).label("max_date"),
        )
        .join(Reservoir, Reservoir.id == ReservoirObservation.reservoir_id)
        .where(Reservoir.district_id == district_id)
        .group_by(ReservoirObservation.reservoir_id)
        .subquery()
    )
    rows = db.execute(
        select(
            func.sum(ReservoirObservation.live_storage_mcm),
            func.sum(ReservoirObservation.designed_live_mcm),
            func.count(ReservoirObservation.id),
            func.max(ReservoirObservation.report_date),
        )
        .join(latest, ReservoirObservation.reservoir_id == latest.c.reservoir_id)
        .where(ReservoirObservation.report_date == latest.c.max_date)
    ).one()
    live, designed, count, as_of = rows
    if not count or not designed or designed <= 0:
        return None
    pct = float(live) / float(designed) * 100.0
    return {
        "live_storage_mcm": round(float(live), 2),
        "designed_live_mcm": round(float(designed), 2),
        "storage_pct": round(pct, 2),
        "reservoirs": int(count),
        "as_of": str(as_of),
    }


def _district_groundwater(db: Session, district_id: int, as_of: date | None = None):
    rows = db.execute(
        select(
            GroundwaterObservation.station_key,
            GroundwaterObservation.observation_date,
            GroundwaterObservation.level_m_bgl,
        )
        .where(GroundwaterObservation.district_id == district_id)
        .order_by(GroundwaterObservation.observation_date)
    ).all()
    if len(rows) < 10:
        return None
    max_date = max(obs_date for _station, obs_date, _level in rows)
    recent_cutoff = max_date - timedelta(days=45)
    latest: dict[str, tuple[date, float]] = {}
    values = []
    for station, obs_date, level in rows:
        values.append(float(level))
        if obs_date >= recent_cutoff and (station not in latest or obs_date > latest[station][0]):
            latest[station] = (obs_date, float(level))
    latest_levels = [item[1] for item in latest.values()]
    if not latest_levels:
        return None
    latest_date = max(item[0] for item in latest.values())
    reference_date = as_of or latest_date
    median_latest = float(np.median(latest_levels))
    percentile = float((np.array(values) <= median_latest).mean() * 100.0)
    # Trend on the last five years of observations.
    cutoff = max_date - timedelta(days=365 * 5)
    recent = [(obs_date, float(level)) for _station, obs_date, level in rows if obs_date >= cutoff]
    slope = 0.0
    if len(recent) >= 8:
        x = np.array([(d - recent[0][0]).days / 365.25 for d, _ in recent])
        y = np.array([v for _, v in recent])
        if np.ptp(x) > 0:
            slope = float(np.polyfit(x, y, 1)[0])
    trend_adjustment = 10.0 if slope > 0.5 else (-10.0 if slope < -0.5 else 0.0)
    score = float(np.clip(percentile + trend_adjustment, 0, 100))
    return {
        "median_latest_level_m": round(median_latest, 2),
        "percentile": round(percentile, 1),
        "trend_m_per_year": round(slope, 3),
        "score": round(score, 1),
        "stations": len(latest_levels),
        "latest_observation": str(latest_date),
        "staleness_days": (reference_date - latest_date).days,
    }


def compute_district_risk(db: Session, as_of: date | None = None) -> dict:
    mh = db.scalar(select(State).where(State.lgd_code == 27))
    if as_of is None:
        as_of = db.scalar(
            select(func.max(RainfallObservation.observation_date)).where(
                RainfallObservation.series_key.like("imd-district:%")
            )
        )
    if as_of is None:
        raise RuntimeError("No IMD district rainfall available to date the risk index")

    districts = db.scalars(
        select(District).where(District.state_id == mh.id).order_by(District.name)
    ).all()
    results = []
    for district in districts:
        rainfall = _district_rainfall(db, district.id, as_of)
        reservoir = _district_reservoir(db, district.id)
        groundwater = _district_groundwater(db, district.id, as_of)
        scores = {}
        if rainfall:
            scores["rainfall"] = rainfall_score(rainfall["departure_pct"])
        if reservoir:
            scores["reservoir"] = float(np.clip(100.0 - reservoir["storage_pct"], 0, 100))
        if groundwater:
            scores["groundwater"] = groundwater["score"]
        total_weight = sum(WEIGHTS[key] for key in scores)
        completeness = total_weight
        if total_weight > 0:
            risk = sum(scores[key] * WEIGHTS[key] for key in scores) / total_weight
        else:
            risk = None
        category = category_for(risk, completeness)
        components = {
            "rainfall": rainfall,
            "reservoir": reservoir,
            "groundwater": groundwater,
            "scores": {key: round(value, 1) for key, value in scores.items()},
        }
        indicator = {
            "scope_key": f"district:{district.lgd_code}",
            "state_id": mh.id,
            "district_id": district.id,
            "as_of_date": as_of,
            "rainfall_score": round(scores["rainfall"], 1) if "rainfall" in scores else None,
            "reservoir_score": round(scores["reservoir"], 1) if "reservoir" in scores else None,
            "groundwater_score": round(scores["groundwater"], 1) if "groundwater" in scores else None,
            "risk_score": round(risk, 1) if risk is not None else None,
            "risk_category": category,
            "data_completeness": round(completeness, 2),
            "weights_json": WEIGHTS,
            "components_json": components,
            "method_version": settings.risk_method_version,
        }
        results.append(
            {
                "district": district.name,
                "district_lgd": district.lgd_code,
                "district_id": district.id,
                "risk_score": indicator["risk_score"],
                "risk_category": category,
                "data_completeness": indicator["data_completeness"],
                "rainfall_score": indicator["rainfall_score"],
                "reservoir_score": indicator["reservoir_score"],
                "groundwater_score": indicator["groundwater_score"],
                "components": components,
            }
        )
        stmt = pg_insert(DroughtIndicator).values(**indicator)
        stmt = stmt.on_conflict_do_update(
            constraint="uq_drought_scope_date",
            set_={
                "rainfall_score": stmt.excluded.rainfall_score,
                "reservoir_score": stmt.excluded.reservoir_score,
                "groundwater_score": stmt.excluded.groundwater_score,
                "risk_score": stmt.excluded.risk_score,
                "risk_category": stmt.excluded.risk_category,
                "data_completeness": stmt.excluded.data_completeness,
                "components_json": stmt.excluded.components_json,
                "weights_json": stmt.excluded.weights_json,
                "method_version": stmt.excluded.method_version,
            },
        )
        db.execute(stmt)
    db.commit()

    scored = [item for item in results if item["risk_score"] is not None]
    state_risk = round(float(np.mean([item["risk_score"] for item in scored])), 1) if scored else None
    return {
        "as_of": str(as_of),
        "districts": results,
        "state_risk_score": state_risk,
        "districts_scored": len(scored),
        "districts_total": len(results),
    }
