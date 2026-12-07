"""Reservoir storage scenario simulation."""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Reservoir, ReservoirObservation

REGION_SUBDIVISION = {
    "Vidarbha": "Vidarbha",
    "Amravati": "Vidarbha",
    "Nagpur": "Vidarbha",
    "Marathwada": "Marathwada",
    "Chhatrapati Sambhajinagar": "Marathwada",
    "Nashik": "Madhya Maharashtra",
    "Pune": "Madhya Maharashtra",
    "Konkan": "Konkan",
}


def _latest(db: Session, reservoir_id: int) -> ReservoirObservation | None:
    return db.scalar(
        select(ReservoirObservation)
        .where(ReservoirObservation.reservoir_id == reservoir_id)
        .order_by(ReservoirObservation.report_date.desc())
        .limit(1)
    )


def simulate_reservoir(
    db: Session,
    reservoir_id: int,
    rainfall_mm: float | None = None,
    days: int = 90,
    demand_mcm_day: float | None = None,
    runoff_coefficient: float = 0.25,
    evaporation_mm_day: float = 5.0,
    initial_storage_pct: float | None = None,
    normal_rainfall_mm: float | None = None,
    scenario: str = "normal",
) -> dict:
    reservoir = db.get(Reservoir, reservoir_id)
    if reservoir is None:
        return {"available": False, "reason": "Reservoir not found"}
    latest = _latest(db, reservoir_id)
    capacity = reservoir.live_capacity_mcm or (latest.designed_live_mcm if latest else None)
    if not capacity:
        return {"available": False, "reason": "Live capacity unavailable for this reservoir"}
    if normal_rainfall_mm is None:
        normal_rainfall_mm = 250.0
    if rainfall_mm is None:
        rainfall_mm = normal_rainfall_mm
    if initial_storage_pct is not None:
        initial = capacity * max(0.0, min(100.0, initial_storage_pct)) / 100.0
    elif latest and latest.live_storage_mcm is not None:
        initial = latest.live_storage_mcm
    else:
        initial = capacity * 0.5
    if demand_mcm_day is None:
        demand_mcm_day = max(0.01, capacity * 0.0005)
    catchment = reservoir.catchment_area_km2
    catchment_source = "reported"
    if not catchment:
        catchment = capacity / (0.9 * runoff_coefficient)
        catchment_source = "estimated from live capacity and assumed 900 mm annual rainfall"
    avg_depth = reservoir.avg_depth_m or 10.0
    daily_inflow = (rainfall_mm / 1000.0) * catchment * runoff_coefficient / max(1, days)
    storage = initial
    series = []
    total_inflow = total_demand = total_evap = 0.0
    empty_day = None
    start = date.today()
    for day in range(1, days + 1):
        spread_area = storage / avg_depth if avg_depth else 0.0
        evaporation = spread_area * evaporation_mm_day * 0.001
        storage = min(capacity, max(0.0, storage + daily_inflow - demand_mcm_day - evaporation))
        total_inflow += daily_inflow
        total_demand += demand_mcm_day
        total_evap += evaporation
        if storage <= 0 and empty_day is None:
            empty_day = day
        if day == 1 or day % 7 == 0 or day == days:
            series.append(
                {
                    "date": (start + timedelta(days=day)).isoformat(),
                    "day": day,
                    "storage_mcm": round(storage, 2),
                    "storage_pct": round(storage / capacity * 100, 1),
                }
            )
    end_pct = storage / capacity * 100
    return {
        "available": True,
        "reservoir": reservoir.name,
        "reservoir_id": reservoir.id,
        "scenario": scenario,
        "as_of": latest.report_date.isoformat() if latest else None,
        "initial_storage_mcm": round(initial, 2),
        "initial_storage_pct": round(initial / capacity * 100, 1),
        "live_capacity_mcm": round(capacity, 2),
        "catchment_area_km2": round(catchment, 1),
        "catchment_source": catchment_source,
        "rainfall_mm": round(rainfall_mm, 1),
        "normal_rainfall_mm": round(normal_rainfall_mm, 1),
        "days": days,
        "demand_mcm_day": round(demand_mcm_day, 4),
        "runoff_coefficient": runoff_coefficient,
        "evaporation_mm_day": evaporation_mm_day,
        "total_inflow_mcm": round(total_inflow, 2),
        "total_demand_mcm": round(total_demand, 2),
        "total_evaporation_mcm": round(total_evap, 2),
        "end_storage_mcm": round(storage, 2),
        "end_storage_pct": round(end_pct, 1),
        "days_to_empty": empty_day,
        "series": series,
        "assumptions": {
            "note": "Scenario estimate, not an official reservoir forecast.",
            "demand": "Default demand is 0.05% of live capacity per day unless overridden.",
            "evaporation": "Evaporation uses storage spread area = storage / assumed depth.",
            "catchment": catchment_source,
        },
        "data_type": "model_estimate",
    }


def scenario_presets(
    db: Session,
    reservoir_id: int,
    normal_rainfall_mm: float = 250.0,
    days: int = 90,
    demand_mcm_day: float | None = None,
) -> list[dict]:
    presets = [
        ("below_normal", "Below normal rainfall", 0.5),
        ("normal", "Normal rainfall", 1.0),
        ("above_normal", "Above normal rainfall", 1.5),
    ]
    return [
        simulate_reservoir(
            db,
            reservoir_id,
            rainfall_mm=normal_rainfall_mm * factor,
            normal_rainfall_mm=normal_rainfall_mm,
            days=days,
            demand_mcm_day=demand_mcm_day,
            scenario=key,
        )
        for key, _label, factor in presets
    ]
