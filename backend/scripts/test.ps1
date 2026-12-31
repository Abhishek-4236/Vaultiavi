$ErrorActionPreference = "Stop"
$backend = Split-Path -Parent $PSScriptRoot
$python = Join-Path $backend ".venv\Scripts\python.exe"
if (!(Test-Path $python)) {
    throw "Create the backend virtual environment first: python -m venv backend\.venv"
}
Push-Location $backend
try {
    & $python -m pytest -v --cov=app --cov-report=term-missing
} finally {
    Pop-Location
}
