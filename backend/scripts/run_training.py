from __future__ import annotations

try:
    from scripts._runtime import ensure_backend_path
except ModuleNotFoundError:
    from _runtime import ensure_backend_path


ensure_backend_path()

from app.db.session import SessionLocal
from app.services.training_service import training_service
from scripts.schema_sync import run_schema_sync


def console_log(message: str) -> None:
    print(f"[TRAIN-CLI] {message}")


def main() -> int:
    print("--- Manual Training Trigger (DB-backed run) ---")
    run_schema_sync()
    training_service.set_log_callback(console_log)
    db = SessionLocal()
    try:
        run = training_service.enqueue_training(db, trigger_source="manual_cli")
        if run is None:
            print("Could not queue training run (another run is active).")
            return 1
        run_id = run.id
    finally:
        db.close()

    print(f"Queued training run #{run_id}. Executing immediately in this process...")
    success = training_service.execute_run(run_id)
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
