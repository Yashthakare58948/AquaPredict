# AquaPredict

AquaPredict is a water-scarcity monitoring, forecasting and decision-support dashboard for Maharashtra, India. It combines official rainfall, reservoir and groundwater observations in a PostgreSQL-backed FastAPI application with a static browser dashboard.

The project is intended for screening and exploration. It does not issue official drought declarations or government forecasts.

## What it includes

- State and district rainfall dashboards using IMD and WRD observations.
- Reservoir live-storage summaries, trends and district rankings from WRD daily reports.
- Groundwater monitoring using CGWB quarterly history and GSDA 6-hourly telemetry.
- A composite district water-stress index with adjustable rainfall, reservoir and groundwater weights.
- SARIMAX rainfall forecasts and reservoir storage scenarios labelled as model estimates.
- CSV, XLSX and PDF report exports.
- Interactive Leaflet maps and Chart.js visualisations served by the FastAPI app.

## Data sources

| Dataset | Publisher | Coverage in this repository |
| --- | --- | --- |
| Daily reservoir storage | Maharashtra Water Resources Department | Up to 6 December 2026 |
| Daily station rainfall | Maharashtra WRD / NWDP | 2021-2026 |
| District and state daily rainfall | India Meteorological Department / NWDP | Up to 6 December 2026 |
| Subdivision monthly rainfall | IMD Pune | 1901-2026, including 1971-2020 normals |
| Quarterly groundwater levels | Central Ground Water Board / NWDP | 1996 to August 2023 |
| Groundwater telemetry | Maharashtra GSDA / NWDP | January to 5 December 2026 |
| Dam inventory and boundaries | NWDP / LGD | Static reference layers |

Groundwater telemetry currently has observations through 5 December 2026 for 13 districts. The remaining districts show their latest available 2026 observations. The older CGWB manual observations are retained for historical context and are never presented as current measurements.

Raw government downloads are included through Git LFS so a clone can run without re-downloading the source data.

## Requirements

- Windows with PowerShell 5.1 or later.
- Python 3.11 or later; the project was tested with Python 3.14.
- Git and Git LFS.
- About 1.5 GB of free disk space for Python packages, portable PostgreSQL and the included data.

## Quick start

```powershell
git lfs install
git clone https://github.com/Yashthakare58948/AquaPredict.git
cd AquaPredict
.\scripts\setup.ps1
.\scripts\run.ps1
```

The setup script:

1. Creates `.env` from `.env.example`.
2. Creates `.venv` and installs `requirements.txt`.
3. Downloads and extracts portable PostgreSQL 17.12 into `.local/`.
4. Initializes the PostgreSQL cluster and creates the `aquapredict` database.
5. Creates tables, seeds reference data and ingests the bundled raw files.
6. Computes the latest district risk index.

The run script starts PostgreSQL and FastAPI, then opens:

```text
http://127.0.0.1:8010/
```

For a quick setup without ingestion, or if dependencies are already installed:

```powershell
.\scripts\setup.ps1 -SkipIngest
.\scripts\setup.ps1 -SkipDependencies
```

Stop the local database with:

```powershell
.\scripts\db_stop.ps1
```

## Manual startup

If the environment is already configured:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8010
```

API documentation is available at `http://127.0.0.1:8010/docs`.

## Refreshing data

Download newer source files into the matching folders under `data/raw/`, then run:

```powershell
.\.venv\Scripts\python.exe scripts\ingest_all.py
.\.venv\Scripts\python.exe scripts\compute_risk.py
```

Ingestion is idempotent and writes an audit record to the database. The source registry is visible at `/api/data-sources`.

## Risk methodology

The district screening index combines:

- 40% rainfall stress from the 90-day district rainfall departure.
- 35% reservoir storage deficit from the latest WRD live-storage percentage.
- 25% groundwater stress from the latest recent-station percentile and a five-year trend adjustment.

Missing indicators are removed and the remaining weights are renormalised. Districts with less than 50% indicator completeness are classified as `Insufficient data`. Category thresholds are Low 0-25, Moderate 25-50, High 50-75 and Severe 75-100.

The index is a screening tool, not a legal or operational drought determination. See `/api/risk/methodology` for the active method metadata.

## Main API routes

- `GET /api/health`
- `GET /api/overview`
- `GET /api/districts`
- `GET /api/rainfall/...`
- `GET /api/reservoirs/...`
- `GET /api/groundwater/...`
- `GET /api/risk/districts`
- `GET /api/reports/export?dataset=risk&format=csv`
- `GET /api/data-sources`

## Project structure

```text
backend/app/        FastAPI, ingestion, analytics and forecasting
frontend/           Static dashboard, styles and vendored browser libraries
scripts/            Setup, ingestion, database, risk and maintenance commands
data/raw/           Official source files tracked with Git LFS
data/processed/     Small derived reference tables
data/geojson/       Simplified map layers served by the API
.local/             Portable PostgreSQL runtime and logs (not committed)
.venv/              Python virtual environment (not committed)
```

## Limitations

- Rainfall outlooks are statistical model estimates, not official IMD forecasts.
- District-level water demand is not available as an official dataset; reservoir scenarios use a documented default demand assumption.
- Reservoir reports cover the major projects matched from WRD PDFs, not every tank in Maharashtra.
- Groundwater station density and observation dates vary by district.
- The current frontend is a static HTML/CSS/JavaScript application served by FastAPI, not a React build.
- The repository does not include production deployment, authentication or Alembic migrations.

## Attribution

Source data remains subject to the terms and attribution requirements of its publishers, including IMD, CGWB, GSDA, the Maharashtra Water Resources Department, NWDP and the Local Government Directory. Cite the original source and observation date when reusing the data.
