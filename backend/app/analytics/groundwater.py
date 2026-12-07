"""Groundwater analytics from CGWB quarterly station observations."""

from __future__ import annotations

from collections import defaultdict
from datetime import timedelta

import numpy as np
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import District, GroundwaterObservation, State


def _quarter(month: int) -> str:
    return f"Q{((month - 1) // 3) + 1}"


def district_series(db: Session, district_id: int) -> list[dict]:
    rows = db.execute(
        select(
            GroundwaterObservation.observation_date,
            GroundwaterObservation.level_m_bgl,
            GroundwaterObservation.station_key,
        )
        .where(GroundwaterObservation.district_id == district_id)
        .order_by(GroundwaterObservation.observation_date)
    ).all()
    buckets: dict[tuple[int, int], list[float]] = defaultdict(list)
    stations: dict[tuple[int, int], set[str]] = defaultdict(set)
    for obs_date, level, station in rows:
        key = (obs_date.year, obs_date.month)
        buckets[key].append(float(level))
        stations[key].add(station)
    result = []
    for (year, month), values in sorted(buckets.items()):
        result.append(
            {
                "date": f"{year}-{month:02d}-01",
                "year": year,
                "month": month,
                "quarter": _quarter(month),
                "median_level_m": round(float(np.median(values)), 2),
                "min_level_m": round(float(np.min(values)), 2),
                "max_level_m": round(float(np.max(values)), 2),
                "stations": len(stations[(year, month)]),
                "observations": len(values),
            }
        )
    return result


def latest_stations(db: Session, district_id: int) -> list[dict]:
    rows = db.execute(
        select(
            GroundwaterObservation.station_name,
            GroundwaterObservation.station_key,
            GroundwaterObservation.latitude,
            GroundwaterObservation.longitude,
            GroundwaterObservation.observation_date,
            GroundwaterObservation.level_m_bgl,
        )
        .where(GroundwaterObservation.district_id == district_id)
        .order_by(GroundwaterObservation.observation_date)
    ).all()
    latest: dict[str, dict] = {}
    for name, key, lat, lon, obs_date, level in rows:
        if key not in latest or obs_date > latest[key]["observation_date"]:
            latest[key] = {
                "station": name,
                "station_key": key,
                "latitude": lat,
                "longitude": lon,
                "observation_date": obs_date,
                "level_m_bgl": round(float(level), 2),
            }
    if not latest:
        return []
    max_date = max(item["observation_date"] for item in latest.values())
    recent_cutoff = max_date - timedelta(days=60)
    result = [
        {**item, "observation_date": item["observation_date"].isoformat()}
        for item in latest.values()
        if item["observation_date"] >= recent_cutoff
    ]
    return sorted(result, key=lambda item: item["station"])


def district_summary(db: Session, district_id: int) -> dict:
    series = district_series(db, district_id)
    if not series:
        return {"available": False}
    latest = series[-1]
    all_levels = [item["median_level_m"] for item in series]
    five_year = series[-20:]
    baseline = float(np.mean([item["median_level_m"] for item in five_year])) if five_year else None
    pre = [item for item in series if item["month"] in (1, 5)]
    post = [item for item in series if item["month"] == 11]
    pre_avg = round(float(np.mean([item["median_level_m"] for item in pre[-8:]])), 2) if pre else None
    post_avg = round(float(np.mean([item["median_level_m"] for item in post[-8:]])), 2) if post else None
    return {
        "available": True,
        "latest_date": latest["date"],
        "latest_median_level_m": latest["median_level_m"],
        "latest_stations": latest["stations"],
        "five_year_mean_m": round(baseline, 2) if baseline is not None else None,
        "pre_monsoon_mean_m": pre_avg,
        "post_monsoon_mean_m": post_avg,
        "monsoon_recharge_m": round(pre_avg - post_avg, 2)
        if pre_avg is not None and post_avg is not None
        else None,
        "series": series,
    }


def state_summary(db: Session) -> dict:
    data = district_map(db)
    districts = data["districts"]
    if not districts:
        return {"available": False}
    levels = [item["median_level_m"] for item in districts]
    return {
        "available": True,
        "latest_date": max(item["latest_date"] for item in districts),
        "stations": sum(item["stations"] for item in districts),
        "districts": len(districts),
        "median_level_m": round(float(np.median(levels)), 2),
        "min_level_m": round(float(np.min(levels)), 2),
        "max_level_m": round(float(np.max(levels)), 2),
        "district_latest_dates": {
            item["district"]: item["latest_date"] for item in districts
        },
    }


def district_map(db: Session) -> dict:
    mh = db.scalar(select(State).where(State.lgd_code == 27))
    rows = db.execute(
        select(
            District.id,
            District.name,
            GroundwaterObservation.observation_date,
            GroundwaterObservation.level_m_bgl,
            GroundwaterObservation.station_key,
        )
        .join(GroundwaterObservation, GroundwaterObservation.district_id == District.id)
        .where(District.state_id == mh.id)
        .order_by(GroundwaterObservation.observation_date)
    ).all()
    latest: dict[int, dict] = {}
    for district_id, name, obs_date, level, station in rows:
        item = latest.setdefault(
            district_id, {"district_id": district_id, "district": name, "levels": {}, "dates": {}}
        )
        item["levels"][station] = float(level)
        item["dates"][station] = obs_date
    result = []
    for district_id, item in latest.items():
        max_date = max(item["dates"].values())
        recent_cutoff = max_date - timedelta(days=60)
        levels = [
            item["levels"][station]
            for station, obs_date in item["dates"].items()
            if obs_date >= recent_cutoff
        ]
        if not levels:
            continue
        result.append(
            {
                "district_id": district_id,
                "district": item["district"],
                "median_level_m": round(float(np.median(levels)), 2),
                "min_level_m": round(float(np.min(levels)), 2),
                "max_level_m": round(float(np.max(levels)), 2),
                "stations": len(levels),
                "latest_date": max_date.isoformat(),
            }
        )
    return {"districts": sorted(result, key=lambda item: item["district"])}


def forecast_district(db: Session, district_id: int, quarters: int = 4) -> dict:
    series = district_series(db, district_id)
    if len(series) < 12:
        return {"available": False, "reason": "Insufficient quarterly observations for a forecast"}
    x = np.array([(item["year"] - series[0]["year"]) * 4 + (item["month"] - 1) / 3 for item in series])
    y = np.array([item["median_level_m"] for item in series])
    order = np.argsort(x)
    x, y = x[order], y[order]
    slope, intercept = np.polyfit(x, y, 1)
    fitted = slope * x + intercept
    residuals = y - fitted
    residual_std = float(np.std(residuals, ddof=1)) if len(y) > 2 else 0.0
    seasonal: dict[int, float] = {}
    for quarter in (1, 2, 3, 4):
        mask = ((np.floor(x) % 4).astype(int) + 1) == quarter
        if mask.any():
            seasonal[quarter] = float(np.mean(residuals[mask]))
    last = series[-1]
    last_index = (last["year"] - series[0]["year"]) * 4 + (last["month"] - 1) / 3
    result = []
    for step in range(1, quarters + 1):
        index = last_index + step
        year = series[0]["year"] + int(index // 4)
        quarter = int(index % 4) + 1
        month = quarter * 3
        value = float(slope * index + intercept + seasonal.get(quarter, 0.0))
        result.append(
            {
                "date": f"{year}-{month:02d}-01",
                "year": year,
                "quarter": f"Q{quarter}",
                "projected_level_m": round(max(0.0, value), 2),
                "lower_bound": round(max(0.0, value - 1.64 * residual_std), 2),
                "upper_bound": round(max(0.0, value + 1.64 * residual_std), 2),
            }
        )
    return {
        "available": True,
        "method": "Linear trend with quarterly seasonal adjustment",
        "trend_m_per_year": round(float(slope) * 4, 3),
        "residual_std_m": round(residual_std, 2),
        "forecast": result,
        "assumptions": "Statistical extrapolation of CGWB station observations; not an official CGWB forecast.",
    }
