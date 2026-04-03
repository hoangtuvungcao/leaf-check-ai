$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $RootDir "backend"
$PythonExe = Join-Path $BackendDir ".venv\Scripts\python.exe"

if (-not (Test-Path (Join-Path $BackendDir "app"))) {
    throw "backend/app not found."
}

if (-not (Test-Path $PythonExe)) {
    throw "$PythonExe not found. Create backend venv first."
}

Push-Location $RootDir
try {
    & $PythonExe -m uvicorn --app-dir $BackendDir app.main:app @args
}
finally {
    Pop-Location
}
