param()

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$pgCtl = Join-Path $root ".local\pgsql\bin\pg_ctl.exe"
$pgData = Join-Path $root ".local\pgdata"
$port = 55432

if (-not (Test-Path -LiteralPath $pgCtl)) {
    Write-Host "PostgreSQL is not installed."
    return
}

$listening = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
if (-not $listening) {
    Write-Host "PostgreSQL is not running on port $port."
    return
}

Write-Host "Stopping PostgreSQL..."
& $pgCtl -D $pgData stop -m fast
if ($LASTEXITCODE -ne 0) {
    throw "PostgreSQL failed to stop."
}

Write-Host "PostgreSQL stopped."
