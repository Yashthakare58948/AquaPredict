from datetime import date, datetime

from sqlalchemy import (
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class State(Base):
    __tablename__ = "states"

    id: Mapped[int] = mapped_column(primary_key=True)
    lgd_code: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120), index=True)
    type: Mapped[str | None] = mapped_column(String(40), nullable=True)

    districts: Mapped[list["District"]] = relationship(back_populates="state")
    reservoirs: Mapped[list["Reservoir"]] = relationship(back_populates="state")


class District(Base):
    __tablename__ = "districts"

    id: Mapped[int] = mapped_column(primary_key=True)
    lgd_code: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    state_id: Mapped[int] = mapped_column(ForeignKey("states.id"), index=True)
    name: Mapped[str] = mapped_column(String(120), index=True)
    centroid_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    centroid_lon: Mapped[float | None] = mapped_column(Float, nullable=True)

    state: Mapped[State] = relationship(back_populates="districts")
    reservoirs: Mapped[list["Reservoir"]] = relationship(back_populates="district")


class DataSource(Base):
    __tablename__ = "data_sources"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(220))
    publisher: Mapped[str] = mapped_column(String(220))
    url: Mapped[str | None] = mapped_column(Text, nullable=True)
    license: Mapped[str | None] = mapped_column(String(120), nullable=True)
    coverage: Mapped[str | None] = mapped_column(Text, nullable=True)
    units: Mapped[str | None] = mapped_column(String(80), nullable=True)
    update_frequency: Mapped[str | None] = mapped_column(String(120), nullable=True)
    retrieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    observation_type: Mapped[str] = mapped_column(String(40), default="government_observation")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class Reservoir(Base):
    __tablename__ = "reservoirs"
    __table_args__ = (UniqueConstraint("normalized_name", "district_id", name="uq_reservoir_name_district"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(220), index=True)
    normalized_name: Mapped[str] = mapped_column(String(220), index=True)
    state_id: Mapped[int] = mapped_column(ForeignKey("states.id"), index=True)
    district_id: Mapped[int] = mapped_column(ForeignKey("districts.id"), index=True)
    region: Mapped[str | None] = mapped_column(String(80), index=True, nullable=True)
    dam_pic: Mapped[str | None] = mapped_column(String(40), nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    location_precision: Mapped[str] = mapped_column(String(20), default="unknown")
    dead_capacity_mcm: Mapped[float | None] = mapped_column(Float, nullable=True)
    live_capacity_mcm: Mapped[float | None] = mapped_column(Float, nullable=True)
    gross_capacity_mcm: Mapped[float | None] = mapped_column(Float, nullable=True)
    catchment_area_km2: Mapped[float | None] = mapped_column(Float, nullable=True)
    avg_depth_m: Mapped[float] = mapped_column(Float, default=10.0)
    source_id: Mapped[int | None] = mapped_column(ForeignKey("data_sources.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    state: Mapped[State] = relationship(back_populates="reservoirs")
    district: Mapped[District] = relationship(back_populates="reservoirs")
    observations: Mapped[list["ReservoirObservation"]] = relationship(
        back_populates="reservoir", cascade="all, delete-orphan"
    )


class ReservoirObservation(Base):
    __tablename__ = "reservoir_observations"
    __table_args__ = (
        UniqueConstraint("reservoir_id", "report_date", name="uq_reservoir_report"),
        Index("ix_reservoir_obs_date", "reservoir_id", "report_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    reservoir_id: Mapped[int] = mapped_column(ForeignKey("reservoirs.id"), index=True)
    report_date: Mapped[date] = mapped_column(Date, index=True)
    observation_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    observation_time: Mapped[str | None] = mapped_column(String(20), nullable=True)
    dead_storage_mcm: Mapped[float | None] = mapped_column(Float, nullable=True)
    live_storage_mcm: Mapped[float | None] = mapped_column(Float, nullable=True)
    gross_storage_mcm: Mapped[float | None] = mapped_column(Float, nullable=True)
    designed_dead_mcm: Mapped[float | None] = mapped_column(Float, nullable=True)
    designed_live_mcm: Mapped[float | None] = mapped_column(Float, nullable=True)
    designed_gross_mcm: Mapped[float | None] = mapped_column(Float, nullable=True)
    storage_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_year_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    data_type: Mapped[str] = mapped_column(String(40), default="government_observation")
    source_id: Mapped[int | None] = mapped_column(ForeignKey("data_sources.id"), nullable=True)
    raw_reference: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    reservoir: Mapped[Reservoir] = relationship(back_populates="observations")


class RainfallObservation(Base):
    __tablename__ = "rainfall_observations"
    __table_args__ = (
        UniqueConstraint("series_key", "observation_date", "granularity", name="uq_rainfall_series_date"),
        Index("ix_rainfall_date", "observation_date"),
        Index("ix_rainfall_district_date", "district_id", "observation_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    series_key: Mapped[str] = mapped_column(String(160), index=True)
    state_id: Mapped[int] = mapped_column(ForeignKey("states.id"), index=True)
    district_id: Mapped[int | None] = mapped_column(ForeignKey("districts.id"), index=True, nullable=True)
    subdivision: Mapped[str | None] = mapped_column(String(120), index=True, nullable=True)
    station_name: Mapped[str | None] = mapped_column(String(220), nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    observation_date: Mapped[date] = mapped_column(Date, index=True)
    granularity: Mapped[str] = mapped_column(String(20), default="daily")
    rainfall_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    normal_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    departure_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    data_type: Mapped[str] = mapped_column(String(40), default="government_observation")
    source_id: Mapped[int | None] = mapped_column(ForeignKey("data_sources.id"), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class GroundwaterObservation(Base):
    __tablename__ = "groundwater_observations"
    __table_args__ = (
        UniqueConstraint("station_key", "observation_date", name="uq_groundwater_station_date"),
        Index("ix_groundwater_district_date", "district_id", "observation_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    station_key: Mapped[str] = mapped_column(String(220), index=True)
    state_id: Mapped[int] = mapped_column(ForeignKey("states.id"), index=True)
    district_id: Mapped[int] = mapped_column(ForeignKey("districts.id"), index=True)
    station_name: Mapped[str] = mapped_column(String(220))
    station_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    observation_date: Mapped[date] = mapped_column(Date, index=True)
    level_m_bgl: Mapped[float] = mapped_column(Float)
    aquifer: Mapped[str | None] = mapped_column(String(160), nullable=True)
    well_depth: Mapped[float | None] = mapped_column(Float, nullable=True)
    data_type: Mapped[str] = mapped_column(String(40), default="government_observation")
    source_id: Mapped[int | None] = mapped_column(ForeignKey("data_sources.id"), nullable=True)


class DroughtIndicator(Base):
    __tablename__ = "drought_indicators"
    __table_args__ = (
        UniqueConstraint("scope_key", "as_of_date", name="uq_drought_scope_date"),
        Index("ix_drought_district_date", "district_id", "as_of_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    scope_key: Mapped[str] = mapped_column(String(80), index=True)
    state_id: Mapped[int] = mapped_column(ForeignKey("states.id"), index=True)
    district_id: Mapped[int | None] = mapped_column(ForeignKey("districts.id"), index=True, nullable=True)
    as_of_date: Mapped[date] = mapped_column(Date, index=True)
    rainfall_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    reservoir_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    groundwater_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    risk_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    risk_category: Mapped[str] = mapped_column(String(40), default="Insufficient data")
    data_completeness: Mapped[float] = mapped_column(Float, default=0.0)
    weights_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    components_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    method_version: Mapped[str] = mapped_column(String(20), default="1.0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ForecastResult(Base):
    __tablename__ = "forecast_results"
    __table_args__ = (
        Index("ix_forecast_entity", "entity_type", "entity_id", "forecast_type"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    entity_type: Mapped[str] = mapped_column(String(40), index=True)
    entity_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    entity_name: Mapped[str] = mapped_column(String(220))
    forecast_type: Mapped[str] = mapped_column(String(40), index=True)
    scenario: Mapped[str | None] = mapped_column(String(40), nullable=True)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    target_date: Mapped[date] = mapped_column(Date, index=True)
    value: Mapped[float] = mapped_column(Float)
    lower_bound: Mapped[float | None] = mapped_column(Float, nullable=True)
    upper_bound: Mapped[float | None] = mapped_column(Float, nullable=True)
    unit: Mapped[str] = mapped_column(String(30))
    model_name: Mapped[str] = mapped_column(String(120))
    metrics_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    assumptions_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    data_type: Mapped[str] = mapped_column(String(40), default="model_estimate")


class ModelRegistry(Base):
    __tablename__ = "model_registry"

    id: Mapped[int] = mapped_column(primary_key=True)
    model_name: Mapped[str] = mapped_column(String(120))
    model_type: Mapped[str] = mapped_column(String(80))
    target: Mapped[str] = mapped_column(String(160))
    version: Mapped[str] = mapped_column(String(40), default="1.0")
    trained_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    train_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    train_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    metrics_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    artifact_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    active: Mapped[bool] = mapped_column(default=True)


class WaterDemand(Base):
    __tablename__ = "water_demand"

    id: Mapped[int] = mapped_column(primary_key=True)
    district_id: Mapped[int] = mapped_column(ForeignKey("districts.id"), index=True)
    as_of_date: Mapped[date] = mapped_column(Date)
    demand_mcm_day: Mapped[float] = mapped_column(Float)
    method: Mapped[str | None] = mapped_column(String(120), nullable=True)
    data_type: Mapped[str] = mapped_column(String(40), default="user_scenario")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class DataImportLog(Base):
    __tablename__ = "data_import_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int | None] = mapped_column(ForeignKey("data_sources.id"), nullable=True)
    filename: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="started")
    rows_read: Mapped[int] = mapped_column(Integer, default=0)
    rows_inserted: Mapped[int] = mapped_column(Integer, default=0)
    rows_skipped: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
