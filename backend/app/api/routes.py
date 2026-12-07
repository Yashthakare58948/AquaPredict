"""HTTP API for AquaPredict."""

from __future__ import annotations

import io
from datetime import date, datetime
from pathlib import Path

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.analytics.dashboard import dashboard_summary, risk_snapshot
from app.analytics.groundwater import (
    district_map as groundwater_map,
    district_series,
    district_summary,
    forecast_district,
    latest_stations,
    state_summary as groundwater_state_summary,
)
from app.analytics.rainfall import (
    SUBDIVISIONS,
    district_current,
    district_map,
    district_monthly,
    state_stress,
    subdivision_annual,
    subdivision_monthly,
)
from app.analytics.reservoirs import (
    district_storage_ranking,
    latest_reservoirs,
    reservoir_detail,
    state_storage_summary,
    storage_trend,
)
from app.analytics.risk import METHOD_VERSION, WEIGHTS
from app.core.config import settings
from app.database.session import get_db
from app.forecasting.rainfall import train_rainfall_forecast
from app.forecasting.reservoir import scenario_presets, simulate_reservoir
from app.models import (
    DataImportLog,
    DataSource,
    District,
    DroughtIndicator,
    RainfallObservation,
    ReservoirObservation,
    State,
)

router = APIRouter(prefix="/api")


class SimulateRequest(BaseModel):
    rainfall_mm: float | None = Field(default=None, ge=0, le=5000)
    days: int = Field(default=90, ge=7, le=365)
    demand_mcm_day: float | None = Field(default=None, ge=0)
    runoff_coefficient: float = Field(default=0.25, ge=0.01, le=0.8)
    evaporation_mm_day: float = Field(default=5.0, ge=0, le=20)
    initial_storage_pct: float | None = Field(default=None, ge=0, le=100)
    normal_rainfall_mm: float = Field(default=250.0, ge=0, le=5000)
    scenario: str = "custom"


@router.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(select(1))
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
        "time": datetime.utcnow().isoformat() + "Z",
    }


@router.get("/overview")
def overview(db: Session = Depends(get_db)):
    return dashboard_summary(db)


@router.get("/states")
def states(db: Session = Depends(get_db)):
    rows = db.execute(
        select(State, func.count(District.id))
        .outerjoin(District, District.state_id == State.id)
        .group_by(State.id)
        .order_by(State.name)
    ).all()
    return {
        "states": [
            {
                "id": state.id,
                "lgd_code": state.lgd_code,
                "name": state.name,
                "type": state.type,
                "districts": int(count),
            }
            for state, count in rows
        ]
    }


@router.get("/districts")
def districts(state_lgd: int = 27, db: Session = Depends(get_db)):
    rows = db.execute(
        select(District, State)
        .join(State, State.id == District.state_id)
        .where(State.lgd_code == state_lgd)
        .order_by(District.name)
    ).all()
    return {
        "state_lgd": state_lgd,
        "districts": [
            {
                "id": district.id,
                "lgd_code": district.lgd_code,
                "name": district.name,
                "latitude": district.centroid_lat,
                "longitude": district.centroid_lon,
            }
            for district, _state in rows
        ],
    }


@router.get("/dashboard")
def dashboard(
    state_lgd: int = 27,
    district_id: int | None = None,
    reservoir_id: int | None = None,
    db: Session = Depends(get_db),
):
    return dashboard_summary(db, state_lgd=state_lgd, district_id=district_id, reservoir_id=reservoir_id)


@router.get("/rainfall/overview")
def rainfall_overview(subdivision: str = "Madhya Maharashtra", db: Session = Depends(get_db)):
    if subdivision not in SUBDIVISIONS:
        raise HTTPException(status_code=400, detail=f"subdivision must be one of {SUBDIVISIONS}")
    return {
        "subdivision": subdivision,
        "monthly": subdivision_monthly(db, subdivision, start_year=1980),
        "annual": subdivision_annual(db, subdivision),
        "current": next(
            (item for item in state_stress(db)["states"] if item["state_lgd"] == 27),
            None,
        ),
        "source": "IMD Pune subdivision rainfall",
    }


@router.get("/rainfall/districts")
def rainfall_districts(days: int = 90, db: Session = Depends(get_db)):
    return district_map(db, days=days)


@router.get("/rainfall/states")
def rainfall_states(days: int = 90, db: Session = Depends(get_db)):
    return state_stress(db, days=days)


@router.get("/rainfall/district/{district_id}")
def rainfall_district(district_id: int, days: int = 90, db: Session = Depends(get_db)):
    district = db.get(District, district_id)
    if district is None:
        raise HTTPException(status_code=404, detail="District not found")
    return {
        "district": {"id": district.id, "name": district.name},
        "current": district_current(db, district_id, days=days),
        "monthly": district_monthly(db, district_id),
        "source": "IMD daily district rainfall; WRD station rainfall for historical months",
    }


@router.get("/rainfall/forecast")
def rainfall_forecast(
    subdivision: str = "Madhya Maharashtra",
    horizon: int = Query(default=12, ge=3, le=24),
    force: bool = False,
    db: Session = Depends(get_db),
):
    if subdivision not in SUBDIVISIONS:
        raise HTTPException(status_code=400, detail=f"subdivision must be one of {SUBDIVISIONS}")
    return train_rainfall_forecast(db, subdivision, horizon=horizon, force=force)


@router.get("/reservoirs")
def reservoirs(
    district_id: int | None = None,
    region: str | None = None,
    search: str | None = None,
    limit: int = Query(default=500, ge=1, le=2000),
    db: Session = Depends(get_db),
):
    return {
        "reservoirs": latest_reservoirs(
            db, district_id=district_id, region=region, search=search, limit=limit
        )
    }


@router.get("/reservoirs/summary")
def reservoirs_summary(db: Session = Depends(get_db)):
    return {
        "state": state_storage_summary(db),
        "districts": district_storage_ranking(db),
        "trend": storage_trend(db),
    }


@router.get("/reservoirs/trend")
def reservoirs_trend(
    reservoir_id: int | None = None,
    days: int = Query(default=730, ge=30, le=3650),
    db: Session = Depends(get_db),
):
    return {"trend": storage_trend(db, reservoir_id=reservoir_id, days=days)}


@router.get("/reservoirs/{reservoir_id}")
def reservoir(reservoir_id: int, db: Session = Depends(get_db)):
    detail = reservoir_detail(db, reservoir_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Reservoir not found")
    return detail


@router.get("/reservoirs/{reservoir_id}/scenarios")
def reservoir_scenarios(
    reservoir_id: int,
    days: int = Query(default=90, ge=7, le=365),
    normal_rainfall_mm: float = Query(default=250.0, ge=0, le=5000),
    db: Session = Depends(get_db),
):
    return {
        "scenarios": scenario_presets(
            db, reservoir_id, normal_rainfall_mm=normal_rainfall_mm, days=days
        )
    }


@router.post("/reservoirs/{reservoir_id}/simulate")
def reservoir_simulate(reservoir_id: int, body: SimulateRequest, db: Session = Depends(get_db)):
    result = simulate_reservoir(db, reservoir_id, **body.model_dump())
    if not result.get("available"):
        raise HTTPException(status_code=404, detail=result.get("reason", "Simulation unavailable"))
    return result


@router.get("/groundwater/summary")
def groundwater_summary(district_id: int | None = None, db: Session = Depends(get_db)):
    if district_id:
        return district_summary(db, district_id)
    return groundwater_state_summary(db)


@router.get("/groundwater/districts")
def groundwater_districts(db: Session = Depends(get_db)):
    return groundwater_map(db)


@router.get("/groundwater/district/{district_id}")
def groundwater_district(district_id: int, db: Session = Depends(get_db)):
    district = db.get(District, district_id)
    if district is None:
        raise HTTPException(status_code=404, detail="District not found")
    return {
        "district": {"id": district.id, "name": district.name},
        "summary": district_summary(db, district_id),
        "stations": latest_stations(db, district_id),
        "forecast": forecast_district(db, district_id),
        "source": "GSDA Maharashtra 6-hourly groundwater telemetry plus CGWB NWDP manual observations",
    }


@router.get("/groundwater/forecast")
def groundwater_forecast(district_id: int, quarters: int = Query(default=4, ge=1, le=8), db: Session = Depends(get_db)):
    return forecast_district(db, district_id, quarters=quarters)


@router.get("/risk/districts")
def risk_districts(as_of: date | None = None, db: Session = Depends(get_db)):
    if as_of is None:
        as_of = db.scalar(select(func.max(DroughtIndicator.as_of_date)))
    if as_of is None:
        return {"available": False, "districts": []}
    rows = db.execute(
        select(DroughtIndicator, District)
        .join(District, District.id == DroughtIndicator.district_id)
        .where(DroughtIndicator.as_of_date == as_of)
        .order_by(DroughtIndicator.risk_score.desc())
    ).all()
    return {
        "available": True,
        "as_of": as_of.isoformat(),
        "method_version": METHOD_VERSION,
        "weights": WEIGHTS,
        "districts": [
            {
                "district_id": district.id,
                "district_lgd": district.lgd_code,
                "district": district.name,
                "risk_score": indicator.risk_score,
                "risk_category": indicator.risk_category,
                "data_completeness": indicator.data_completeness,
                "rainfall_score": indicator.rainfall_score,
                "reservoir_score": indicator.reservoir_score,
                "groundwater_score": indicator.groundwater_score,
                "components": indicator.components_json,
            }
            for indicator, district in rows
        ],
    }


@router.get("/risk/states")
def risk_states(days: int = 90, db: Session = Depends(get_db)):
    return state_stress(db, days=days)


@router.get("/risk/methodology")
def risk_methodology():
    return {
        "method_version": METHOD_VERSION,
        "weights": WEIGHTS,
        "rainfall": "90-day IMD district rainfall departure from normal; piecewise score.",
        "reservoir": "100 minus latest live storage percentage.",
        "groundwater": "Latest recent-station percentile from GSDA telemetry and CGWB history, with a 5-year trend adjustment.",
        "completeness": "Available indicators are renormalized; below 0.5 is Insufficient data.",
        "categories": {"Low": "0-25", "Moderate": "25-50", "High": "50-75", "Severe": "75-100"},
        "note": "Screening index, not an official drought declaration.",
    }


@router.get("/data-sources")
def data_sources(db: Session = Depends(get_db)):
    sources = db.execute(select(DataSource).order_by(DataSource.name)).scalars().all()
    logs = db.execute(
        select(DataImportLog).order_by(DataImportLog.started_at.desc()).limit(20)
    ).scalars().all()
    return {
        "sources": [
            {
                "code": source.code,
                "name": source.name,
                "publisher": source.publisher,
                "url": source.url,
                "license": source.license,
                "coverage": source.coverage,
                "units": source.units,
                "update_frequency": source.update_frequency,
                "retrieved_at": source.retrieved_at.isoformat() if source.retrieved_at else None,
                "observation_type": source.observation_type,
                "notes": source.notes,
            }
            for source in sources
        ],
        "import_logs": [
            {
                "filename": log.filename,
                "status": log.status,
                "rows_read": log.rows_read,
                "rows_inserted": log.rows_inserted,
                "rows_skipped": log.rows_skipped,
                "error": log.error,
                "started_at": log.started_at.isoformat(),
                "finished_at": log.finished_at.isoformat() if log.finished_at else None,
            }
            for log in logs
        ],
    }


@router.get("/geodata/{name}")
def geodata(name: str):
    allowed = {
        "states": "states_simplified.geojson",
        "districts": "districts_maharashtra.geojson",
        "dams": "dams_maharashtra.geojson",
    }
    filename = allowed.get(name)
    if not filename:
        raise HTTPException(status_code=404, detail="GeoJSON layer not found")
    path = settings.geojson_path / filename
    if not path.exists():
        raise HTTPException(status_code=404, detail="GeoJSON file not generated")
    return FileResponse(path, media_type="application/geo+json")


def _report_frame(dataset: str, db: Session) -> tuple[pd.DataFrame, str]:
    if dataset == "risk":
        data = risk_districts(db=db)
        frame = pd.DataFrame(data["districts"])
        return frame, "risk"
    if dataset == "reservoirs":
        frame = pd.DataFrame(latest_reservoirs(db, limit=2000))
        return frame, "reservoirs"
    if dataset == "rainfall":
        frame = pd.DataFrame(district_map(db)["districts"])
        return frame, "rainfall"
    if dataset == "groundwater":
        frame = pd.DataFrame(groundwater_map(db)["districts"])
        return frame, "groundwater"
    raise HTTPException(status_code=400, detail="dataset must be risk, reservoirs, rainfall or groundwater")


@router.get("/reports/export")
def export_report(
    dataset: str = "risk",
    format: str = "csv",
    db: Session = Depends(get_db),
):
    frame, label = _report_frame(dataset, db)
    stamp = date.today().isoformat()
    if format == "csv":
        buffer = io.StringIO()
        frame.to_csv(buffer, index=False)
        return StreamingResponse(
            iter([buffer.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="aquapredict-{label}-{stamp}.csv"'},
        )
    if format == "xlsx":
        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
            frame.to_excel(writer, index=False, sheet_name=label.title())
        buffer.seek(0)
        return StreamingResponse(
            buffer,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="aquapredict-{label}-{stamp}.xlsx"'},
        )
    if format == "pdf":
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
        from reportlab.lib.styles import getSampleStyleSheet

        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=landscape(A4), title=f"AquaPredict {label} report")
        styles = getSampleStyleSheet()
        elements = [
            Paragraph(f"AquaPredict - {label.title()} report", styles["Title"]),
            Paragraph(f"Generated {stamp}. Source: government observation datasets. Model values are estimates.", styles["Normal"]),
        ]
        columns = list(frame.columns)[:10]
        table_data = [columns] + [
            [str(row.get(column, "")) for column in columns] for _, row in frame.head(300).iterrows()
        ]
        table = Table(table_data, repeatRows=1)
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0e7490")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTSIZE", (0, 0), (-1, -1), 6),
                    ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                ]
            )
        )
        elements.append(table)
        doc.build(elements)
        buffer.seek(0)
        return StreamingResponse(
            buffer,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="aquapredict-{label}-{stamp}.pdf"'},
        )
    raise HTTPException(status_code=400, detail="format must be csv, xlsx or pdf")
