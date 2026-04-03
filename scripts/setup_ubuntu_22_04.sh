#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"

echo "[1/5] Checking required tools"
command -v python3 >/dev/null 2>&1 || { echo "python3 is required"; exit 1; }
command -v flutter >/dev/null 2>&1 || { echo "flutter is required"; exit 1; }

echo "[2/5] Creating backend virtual environment"
cd "$BACKEND_DIR"
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt

echo "[3/5] Creating backend .env from template if needed"
if [[ ! -f .env ]]; then
  cp .env.example .env
fi

echo "[4/5] Installing Flutter dependencies"
cd "$FRONTEND_DIR"
flutter pub get

echo "[5/5] Setup completed"
echo "Next commands:"
echo "  ./backendw --host 127.0.0.1 --port 8000 --reload"
echo "  ./flutterw run -d chrome"
echo "  cd backend && .venv/bin/python scripts/run_training_worker.py"
