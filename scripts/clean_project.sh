#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

cd "$ROOT_DIR/backend"
if [[ -x ".venv/bin/python" ]]; then
  .venv/bin/python scripts/cleanup_dev.py
else
  python3 scripts/cleanup_dev.py
fi

rm -rf "$ROOT_DIR/frontend/.dart_tool" "$ROOT_DIR/frontend/build"
rm -f "$ROOT_DIR/leaf_check.db"

echo "Project cleanup completed. Dataset, model_weights and training_data were kept."
