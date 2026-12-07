param()

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$pgCtl = Join-Path $root ".local\pgsql\bin\pg_ctl.exe"
$pgData = Join-Path $root ".local\pgdata"
$log = Join-Path $root ".local\pg.log"
$port = 55432

if (-not (Test-Path -LiteralPath $pgCtl)) {
    throw "PostgreSQL is not installed. Run .\scripts\setup.ps1 first."
}
if (-not (Test-Path -LiteralPath (Join-Path $pgData "PG_VERSION"))) {
    throw "PostgreSQL data directory is not initialized. Run .\scripts\setup.ps1 first."
}

$listening = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
if (-not $listening) {
    Write-Host "Starting PostgreSQL on port $port..."
    & $pgCtl -D $pgData -o "-p $port" -l $log start
    if ($LASTEXITCODE -ne 0) {
        throw "PostgreSQL failed to start. Check $log."
    }
    Start-Sleep -Seconds 2
}
else {
    Write-Host "PostgreSQL is already running on port $port."
}

if (-not (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue)) {
    if (Test-Path -LiteralPath $log) {
        Get-Content -LiteralPath $log -Tail 30
    }
    throw "PostgreSQL did not open port $port."
}

Write-Host "PostgreSQL is ready on port $port."
