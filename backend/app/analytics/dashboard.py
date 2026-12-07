"""Dashboard aggregation across rainfall, reservoirs, groundwater and risk."""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.analytics.groundwater import (
    district_summary as groundwater_summary,
    state_summary as groundwater_state_summary,
)
from app.analytics.rainfall import district_current, state_stress
from app.analytics.reservoirs import (
    district_storage_ranking,
    latest_reservoirs,
    state_storage_summary,
    storage_trend,
)
from app.models import District, DroughtIndicator, RainfallObservation, State


def monthly_state_rainfall(db: Session, state_lgd: int = 27, months: int = 24) -> list[dict]:
    start = date.today() - timedelta(days=31 * months)
    rows = db.execute(
        select(
            func.date_trunc("month", RainfallObservation.observation_date).label("month"),
            func.sum(RainfallObservation.rainfall_mm),
            func.sum(RainfallObservation.normal_mm),
        )
        .where(
            RainfallObservation.series_key == f"imd-state:{state_lgd}",
            RainfallObservation.observation_date >= start,
        )
        .group_by("month")
        .order_by("month")
    ).all()
    return [
        {
            "month": month.date().isoformat(),
            "actual_mm": round(float(actual), 1) if actual is not None else None,
            "normal_mm": round(float(normal), 1) if normal is not None else None,
        }
        for month, actual, normal in rows
    ]


def risk_snapshot(db: Session) -> dict:
    as_of = db.scalar(select(func.max(DroughtIndicator.as_of_date)))
    if as_of is None:
        return {"available": False}
    rows = db.execute(
        select(DroughtIndicator).where(DroughtIndicator.as_of_date == as_of)
    ).scalars().all()
    counts: dict[str, int] = {}
    scores = []
    for row in rows:
        counts[row.risk_category] = counts.get(row.risk_category, 0) + 1
        if row.risk_score is not None:
            scores.append(row.risk_score)
    return {
        "available": True,
        "as_of": as_of.isoformat(),
        "districts": len(rows),
        "average_risk": round(sum(scores) / len(scores), 1) if scores else None,
        "categories": counts,
        "method_version": rows[0].method_version if rows else None,
    }


def dashboard_summary(
    db: Session,
    state_lgd: int = 27,
    district_id: int | None = None,
    reservoir_id: int | None = None,
) -> dict:
    state = db.scalar(select(State).where(State.lgd_code == state_lgd))
    if state is None:
        return {"available": False, "reason": "State not found"}
    district = db.get(District, district_id) if district_id else None

    if district_id:
        reservoirs = latest_reservoirs(db, district_id=district_id)
        live = sum(item["live_storage_mcm"] or 0 for item in reservoirs)
        designed = sum(item["designed_live_mcm"] or 0 for item in reservoirs)
        storage = {
            "available": bool(reservoirs),
            "reservoirs": len(reservoirs),
            "live_storage_mcm": round(live, 1),
            "designed_live_mcm": round(designed, 1),
            "storage_pct": round(live / designed * 100, 1) if designed else None,
            "as_of": max((item["report_date"] for item in reservoirs), default=None),
        }
        rainfall = district_current(db, district_id)
        gw = groundwater_summary(db, district_id)
    else:
        storage = state_storage_summary(db)
        stress = state_stress(db)
        mh_stress = next(
            (item for item in stress["states"] if item["state_lgd"] == state_lgd),
            None,
        )
        rainfall = {
            "available": bool(mh_stress and mh_stress["departure_pct"] is not None),
            "as_of": stress["as_of"],
            "window_days": stress["window_days"],
            "actual_mm": mh_stress["actual_mm"] if mh_stress else None,
            "normal_mm": mh_stress["normal_mm"] if mh_stress else None,
            "departure_pct": mh_stress["departure_pct"] if mh_stress else None,
            "score": mh_stress["rainfall_stress_score"] if mh_stress else None,
        }
        gw = groundwater_state_summary(db)

    risk = risk_snapshot(db)
    risk_district = None
    if district_id:
        row = db.scalar(
            select(DroughtIndicator)
            .where(DroughtIndicator.district_id == district_id)
            .order_by(DroughtIndicator.as_of_date.desc())
        )
        if row:
            risk_district = {
                "as_of": row.as_of_date.isoformat(),
                "risk_score": row.risk_score,
                "risk_category": row.risk_category,
                "data_completeness": row.data_completeness,
                "rainfall_score": row.rainfall_score,
                "reservoir_score": row.reservoir_score,
                "groundwater_score": row.groundwater_score,
                "components": row.components_json,
            }

    trend = storage_trend(db, reservoir_id=reservoir_id, days=730)
    ranking = district_storage_ranking(db)
    return {
        "available": True,
        "state": {"id": state.id, "lgd_code": state.lgd_code, "name": state.name},
        "district": {"id": district.id, "name": district.name} if district else None,
        "as_of": storage.get("as_of") or rainfall.get("as_of"),
        "storage": storage,
        "rainfall": rainfall,
        "groundwater": {
            "available": bool(gw and gw.get("available")),
            "latest_date": gw.get("latest_date") if gw else None,
            "latest_median_level_m": (
                gw.get("latest_median_level_m") or gw.get("median_level_m")
            ) if gw else None,
            "latest_stations": gw.get("latest_stations") or gw.get("stations") if gw else None,
            "districts": gw.get("districts") if gw else None,
            "monsoon_recharge_m": gw.get("monsoon_recharge_m") if gw else None,
        },
        "risk": risk,
        "risk_district": risk_district,
        "storage_trend": trend[-24:],
        "monthly_rainfall": monthly_state_rainfall(db, state_lgd, 24),
        "district_storage_ranking": ranking,
        "reservoirs": latest_reservoirs(db, district_id=district_id, limit=500)
        if district_id
        else latest_reservoirs(db, limit=20),
    }
