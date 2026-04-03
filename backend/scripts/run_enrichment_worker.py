from __future__ import annotations

"""Worker nen xu ly queue enrichment tri thuc benh cay."""

try:
    from scripts._runtime import ensure_backend_path
except ModuleNotFoundError:
    from _runtime import ensure_backend_path


ensure_backend_path()

from app.core.config import cai_dat
from app.services.knowledge_enrichment_service import knowledge_enrichment_service
from scripts.schema_sync import run_schema_sync


def main() -> int:
    run_schema_sync()
    knowledge_enrichment_service.run_worker_loop(cai_dat.ENRICHMENT_WORKER_POLL_SECONDS)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
