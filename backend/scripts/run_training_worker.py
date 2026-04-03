from __future__ import annotations

"""Worker chay nen de xu ly training run trong DB."""

try:
    from scripts._runtime import ensure_backend_path
except ModuleNotFoundError:
    from _runtime import ensure_backend_path


ensure_backend_path()

from app.core.config import cai_dat
from app.services.training_service import training_service
from scripts.schema_sync import run_schema_sync


def main() -> int:
    run_schema_sync()
    training_service.run_worker_loop(cai_dat.TRAINING_WORKER_POLL_SECONDS)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
