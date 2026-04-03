$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$BackendDir = Join-Path $RootDir "backend"
$FrontendDir = Join-Path $RootDir "frontend"

Write-Host "[1/5] Checking required tools"
if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
    throw "Python launcher 'py' is required."
}
if (-not (Get-Command flutter -ErrorAction SilentlyContinue)) {
    throw "Flutter is required."
}

Write-Host "[2/5] Creating backend virtual environment"
Push-Location $BackendDir
try {
    py -3 -m venv .venv
    & .\.venv\Scripts\python.exe -m pip install --upgrade pip
    & .\.venv\Scripts\python.exe -m pip install -r requirements.txt

    Write-Host "[3/5] Creating backend .env from template if needed"
    if (-not (Test-Path ".env")) {
        Copy-Item ".env.example" ".env"
    }
}
finally {
    Pop-Location
}

Write-Host "[4/5] Installing Flutter dependencies"
Push-Location $FrontendDir
try {
    flutter pub get
}
finally {
    Pop-Location
}

Write-Host "[5/5] Setup completed"
Write-Host "Next commands:"
Write-Host "  .\backendw.ps1 --host 127.0.0.1 --port 8000 --reload"
Write-Host "  .\flutterw.ps1 run -d chrome"
Write-Host "  cd backend; .\.venv\Scripts\python.exe scripts\run_training_worker.py"
