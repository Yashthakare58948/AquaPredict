param(
    [switch]$SkipDependencies,
    [switch]$SkipIngest
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root

$venvPython = Join-Path $root ".venv\Scripts\python.exe"
$postgresZipUrl = "https://get.enterprisedb.com/postgresql/postgresql-17.12-1-windows-x64-binaries.zip"
$postgresZip = Join-Path $root ".local\downloads\postgresql-17.12-1-windows-x64-binaries.zip"
$postgresRoot = Join-Path $root ".local\pgsql"
$postgresData = Join-Path $root ".local\pgdata"
$postgresPort = 55432

if (-not (Test-Path -LiteralPath (Join-Path $root ".env"))) {
    Copy-Item -LiteralPath (Join-Path $root ".env.example") -Destination (Join-Path $root ".env")
    Write-Host "Created .env from .env.example."
}

if (-not (Test-Path -LiteralPath $venvPython)) {
    $python = Get-Command python -ErrorAction SilentlyContinue
    if (-not $python) {
        throw "Python 3.11+ is required and was not found on PATH."
    }
    Write-Host "Creating Python virtual environment..."
    & $python.Source -m venv (Join-Path $root ".venv")
    if ($LASTEXITCODE -ne 0) {
        throw "Could not create the virtual environment."
    }
}

if (-not $SkipDependencies) {
    Write-Host "Installing Python dependencies..."
    & $venvPython -m pip install --upgrade pip
    if ($LASTEXITCODE -ne 0) {
        throw "Could not upgrade pip."
    }
    & $venvPython -m pip install -r (Join-Path $root "requirements.txt")
    if ($LASTEXITCODE -ne 0) {
        throw "Could not install requirements.txt."
    }
}

if (-not (Test-Path -LiteralPath (Join-Path $postgresRoot "bin\pg_ctl.exe"))) {
    $downloads = Split-Path -Parent $postgresZip
    New-Item -ItemType Directory -Force -Path $downloads | Out-Null
    if (-not (Test-Path -LiteralPath $postgresZip)) {
        Write-Host "Downloading portable PostgreSQL 17.12 (about 386 MB)..."
        Invoke-WebRequest -Uri $postgresZipUrl -OutFile $postgresZip -UseBasicParsing
    }
    Write-Host "Extracting PostgreSQL..."
    Expand-Archive -LiteralPath $postgresZip -DestinationPath (Join-Path $root ".local") -Force
}

if (-not (Test-Path -LiteralPath (Join-Path $postgresData "PG_VERSION"))) {
    if (Test-Path -LiteralPath $postgresData) {
        throw "$postgresData exists but is not an initialized PostgreSQL cluster. Remove it manually and retry."
    }
    Write-Host "Initializing PostgreSQL data directory..."
    & (Join-Path $postgresRoot "bin\initdb.exe") -D $postgresData -U aquapredict --auth=trust --encoding=UTF8 --locale=C
    if ($LASTEXITCODE -ne 0) {
        throw "initdb failed."
    }
}

& (Join-Path $PSScriptRoot "db_start.ps1")

$psql = Join-Path $postgresRoot "bin\psql.exe"
$createdb = Join-Path $postgresRoot "bin\createdb.exe"
$env:PGPASSWORD = "aquapredict"
$databaseExists = & $psql -w -h 127.0.0.1 -p $postgresPort -U aquapredict -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname = 'aquapredict';"
if (($databaseExists -join "").Trim() -ne "1") {
    Write-Host "Creating aquapredict database..."
    & $createdb -w -h 127.0.0.1 -p $postgresPort -U aquapredict aquapredict
    if ($LASTEXITCODE -ne 0) {
        throw "Could not create the aquapredict database."
    }
}

Write-Host "Creating tables and seeding reference data..."
& $venvPython (Join-Path $root "scripts\init_db.py")
if ($LASTEXITCODE -ne 0) {
    throw "Database initialization failed."
}

if (-not $SkipIngest) {
    $raw = Join-Path $root "data\raw"
    $hasRawData = (Get-ChildItem -LiteralPath $raw -Recurse -File -ErrorAction SilentlyContinue | Select-Object -First 1) -ne $null
    if ($hasRawData) {
        Write-Host "Ingesting government datasets. This can take several minutes..."
        & $venvPython (Join-Path $root "scripts\ingest_all.py")
        if ($LASTEXITCODE -ne 0) {
            throw "Data ingestion failed."
        }
        Write-Host "Computing the district risk index..."
        & $venvPython (Join-Path $root "scripts\compute_risk.py")
        if ($LASTEXITCODE -ne 0) {
            throw "Risk computation failed."
        }
    }
    else {
        Write-Host "No raw data found; skipping ingestion."
    }
}

Write-Host ""
Write-Host "Setup complete."
Write-Host "Start the app with: .\scripts\run.ps1"
