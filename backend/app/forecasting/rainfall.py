"""Statistical rainfall forecasting for IMD subdivisions."""

from __future__ import annotations

from datetime import datetime

import numpy as np
import pandas as pd
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from statsmodels.tsa.statespace.sarimax import SARIMAX

from app.analytics.rainfall import subdivision_monthly
from app.models import ForecastResult, ModelRegistry

MODEL_NAME = "SARIMAX(1,0,1)(1,1,1,12)"
MODEL_VERSION = "rainfall-sarimax-v1"


def _series(db: Session, subdivision: str) -> pd.Series:
    rows = subdivision_monthly(db, subdivision)
    if not rows:
        return pd.Series(dtype=float)
    frame = pd.DataFrame(rows)
    frame["date"] = pd.to_datetime(frame["date"])
    frame = frame.set_index("date").sort_index()
    series = frame["actual_mm"].astype(float)
    full_index = pd.date_range(series.index.min(), series.index.max(), freq="MS")
    return series.reindex(full_index).interpolate(limit_direction="both")


def _metrics(actual: np.ndarray, predicted: np.ndarray) -> dict:
    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)
    mask = np.isfinite(actual) & np.isfinite(predicted)
    actual, predicted = actual[mask], predicted[mask]
    if len(actual) == 0:
        return {}
    mae = float(np.mean(np.abs(actual - predicted)))
    rmse = float(np.sqrt(np.mean((actual - predicted) ** 2)))
    denom = float(np.sum((actual - actual.mean()) ** 2))
    r2 = 1 - float(np.sum((actual - predicted) ** 2)) / denom if denom else None
    return {"mae_mm": round(mae, 2), "rmse_mm": round(rmse, 2), "r2": round(r2, 3) if r2 is not None else None}


def _seasonal_naive(series: pd.Series, steps: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    monthly_mean = series.groupby(series.index.month).mean()
    recent = series.tail(36).mean()
    long_term = series.mean()
    factor = recent / long_term if long_term else 1.0
    last_year = series.index.max().year
    forecast = []
    for step in range(1, steps + 1):
        target = series.index.max() + pd.DateOffset(months=step)
        base = monthly_mean.get(target.month, long_term)
        forecast.append(float(base * factor))
    values = np.array(forecast)
    spread = float(series.tail(36).std())
    return values, np.maximum(0, values - 1.64 * spread), values + 1.64 * spread


def train_rainfall_forecast(db: Session, subdivision: str, horizon: int = 12, force: bool = False) -> dict:
    existing = db.scalars(
        select(ForecastResult)
        .where(
            ForecastResult.entity_type == "subdivision",
            ForecastResult.entity_name == subdivision,
            ForecastResult.forecast_type == "rainfall",
            ForecastResult.model_name == MODEL_NAME,
        )
        .order_by(ForecastResult.issued_at.desc())
        .limit(1)
    ).first()
    if existing and not force:
        age_days = (datetime.utcnow() - existing.issued_at).total_seconds() / 86400
        count = db.scalar(
            select(ForecastResult.id)
            .where(
                ForecastResult.entity_type == "subdivision",
                ForecastResult.entity_name == subdivision,
                ForecastResult.forecast_type == "rainfall",
                ForecastResult.issued_at == existing.issued_at,
            )
            .limit(1)
        )
        if age_days < 7 and count:
            rows = db.scalars(
                select(ForecastResult)
                .where(
                    ForecastResult.entity_type == "subdivision",
                    ForecastResult.entity_name == subdivision,
                    ForecastResult.forecast_type == "rainfall",
                    ForecastResult.issued_at == existing.issued_at,
                )
                .order_by(ForecastResult.target_date)
            ).all()
            return {
                "available": True,
                "cached": True,
                "subdivision": subdivision,
                "model": existing.model_name,
                "metrics": existing.metrics_json or {},
                "issued_at": existing.issued_at.isoformat(),
                "assumptions": existing.assumptions_json or {},
                "forecast": [
                    {
                        "date": row.target_date.isoformat(),
                        "value_mm": round(row.value, 1),
                        "lower_mm": round(row.lower_bound, 1) if row.lower_bound is not None else None,
                        "upper_mm": round(row.upper_bound, 1) if row.upper_bound is not None else None,
                    }
                    for row in rows
                ],
            }

    series = _series(db, subdivision)
    if len(series) < 60:
        return {"available": False, "reason": "Insufficient monthly history for forecasting"}

    train_end = pd.Timestamp("2022-12-01")
    train = series[series.index <= train_end]
    test = series[series.index > train_end]
    metrics: dict = {}
    model_label = MODEL_NAME
    assumptions = {
        "method": "SARIMAX on IMD subdivision monthly rainfall",
        "note": "Statistical projection, not an official IMD forecast.",
        "training": f"{series.index.min().date()} to {train_end.date()}",
        "validation": f"{test.index.min().date()} to {test.index.max().date()}" if len(test) else None,
    }
    try:
        validation_model = SARIMAX(
            train,
            order=(1, 0, 1),
            seasonal_order=(1, 1, 1, 12),
            enforce_stationarity=False,
            enforce_invertibility=False,
        ).fit(disp=False, maxiter=100)
        predicted = validation_model.predict(start=test.index.min(), end=test.index.max())
        metrics = _metrics(test.values, np.asarray(predicted))
        final_model = SARIMAX(
            series,
            order=(1, 0, 1),
            seasonal_order=(1, 1, 1, 12),
            enforce_stationarity=False,
            enforce_invertibility=False,
        ).fit(disp=False, maxiter=100)
        forecast_obj = final_model.get_forecast(steps=horizon)
        values = np.maximum(0, forecast_obj.predicted_mean.values)
        conf = forecast_obj.conf_int(alpha=0.20)
        lower = np.maximum(0, conf.iloc[:, 0].values)
        upper = np.maximum(0, conf.iloc[:, 1].values)
        metrics["aic"] = round(float(final_model.aic), 2)
        metrics["bic"] = round(float(final_model.bic), 2)
    except Exception as exc:  # statistical fallback keeps the endpoint usable
        values, lower, upper = _seasonal_naive(series, horizon)
        model_label = "SeasonalNaive(monthly mean, recent trend)"
        metrics = {"fallback_reason": str(exc)[:180]}
        assumptions["method"] = "Seasonal naive fallback"

    last_date = series.index.max()
    targets = pd.date_range(last_date + pd.DateOffset(months=1), periods=horizon, freq="MS")
    issued_at = datetime.utcnow()
    db.execute(
        delete(ForecastResult).where(
            ForecastResult.entity_type == "subdivision",
            ForecastResult.entity_name == subdivision,
            ForecastResult.forecast_type == "rainfall",
        )
    )
    for target, value, low, high in zip(targets, values, lower, upper):
        db.add(
            ForecastResult(
                entity_type="subdivision",
                entity_name=subdivision,
                forecast_type="rainfall",
                issued_at=issued_at,
                target_date=target.date(),
                value=float(value),
                lower_bound=float(low),
                upper_bound=float(high),
                unit="mm/month",
                model_name=model_label,
                metrics_json=metrics,
                assumptions_json=assumptions,
                data_type="model_estimate",
            )
        )
    registry = db.scalar(select(ModelRegistry).where(ModelRegistry.version == MODEL_VERSION))
    if registry is None:
        registry = ModelRegistry(
            model_name=model_label,
            model_type="time_series",
            target="IMD subdivision monthly rainfall",
            version=MODEL_VERSION,
            trained_at=issued_at,
            train_start=series.index.min().date(),
            train_end=series.index.max().date(),
            metrics_json=metrics,
            active=True,
        )
        db.add(registry)
    else:
        registry.trained_at = issued_at
        registry.metrics_json = metrics
    db.commit()
    return {
        "available": True,
        "cached": False,
        "subdivision": subdivision,
        "model": model_label,
        "metrics": metrics,
        "issued_at": issued_at.isoformat(),
        "assumptions": assumptions,
        "forecast": [
            {
                "date": target.date().isoformat(),
                "value_mm": round(float(value), 1),
                "lower_mm": round(float(low), 1),
                "upper_mm": round(float(high), 1),
            }
            for target, value, low, high in zip(targets, values, lower, upper)
        ],
    }
