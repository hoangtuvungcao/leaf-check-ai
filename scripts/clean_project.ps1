$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$BackendDir = Join-Path $RootDir "backend"
$BackendPython = Join-Path $BackendDir ".venv\Scripts\python.exe"

Push-Location $BackendDir
try {
    if (Test-Path $BackendPython) {
        & $BackendPython scripts\cleanup_dev.py
    }
    else {
        py -3 scripts\cleanup_dev.py
    }
}
finally {
    Pop-Location
}

Remove-Item -Recurse -Force (Join-Path $RootDir "frontend\.dart_tool") -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force (Join-Path $RootDir "frontend\build") -ErrorAction SilentlyContinue
Remove-Item -Force (Join-Path $RootDir "leaf_check.db") -ErrorAction SilentlyContinue

Write-Host "Project cleanup completed. Dataset, model_weights and training_data were kept."
