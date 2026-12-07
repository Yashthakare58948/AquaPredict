param(
    [int]$Port = 8010,
    [switch]$NoBrowser
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root

$venvPython = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $venvPython)) {
    throw "Virtual environment not found. Run .\scripts\setup.ps1 first."
}

& (Join-Path $PSScriptRoot "db_start.ps1")

$listening = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if (-not $listening) {
    $stdout = Join-Path $root ".local\uvicorn.out.log"
    $stderr = Join-Path $root ".local\uvicorn.err.log"
    Write-Host "Starting AquaPredict on http://127.0.0.1:$Port ..."
    Start-Process -FilePath $venvPython `
        -ArgumentList @("-m", "uvicorn", "app.main:app", "--app-dir", "backend", "--host", "127.0.0.1", "--port", "$Port") `
        -WorkingDirectory $root `
        -RedirectStandardOutput $stdout `
        -RedirectStandardError $stderr `
        | Out-Null
}

$ready = $false
for ($attempt = 0; $attempt -lt 40; $attempt++) {
    try {
        $response = Invoke-WebRequest -Uri "http://127.0.0.1:$Port/api/health" -UseBasicParsing -TimeoutSec 2
        if ($response.StatusCode -eq 200) {
            $ready = $true
            break
        }
    }
    catch {
        Start-Sleep -Seconds 1
    }
}

if (-not $ready) {
    $stderr = Join-Path $root ".local\uvicorn.err.log"
    if (Test-Path -LiteralPath $stderr) {
        Get-Content -LiteralPath $stderr -Tail 30
    }
    throw "AquaPredict did not become ready on port $Port."
}

Write-Host "AquaPredict is running at http://127.0.0.1:$Port/"
if (-not $NoBrowser) {
    Start-Process "http://127.0.0.1:$Port/"
}
