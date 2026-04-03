$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$FrontendDir = Join-Path $RootDir "frontend"

if (-not (Test-Path (Join-Path $FrontendDir "pubspec.yaml"))) {
    throw "frontend/pubspec.yaml not found."
}

Push-Location $FrontendDir
try {
    & flutter @args
}
finally {
    Pop-Location
}
