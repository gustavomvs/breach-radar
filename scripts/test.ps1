$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if (-not $env:TEST_DATABASE_URL) {
    $env:TEST_DATABASE_URL = "postgresql+psycopg2://breach:breach@localhost:5432/breach_radar_test"
}

.\.venv\Scripts\python.exe -m pytest @args
