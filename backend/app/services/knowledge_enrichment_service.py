from __future__ import annotations

"""Worker enrich tri thuc benh cay voi retry, timeout logic va rate limit co ban."""

import time
from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.config import cai_dat
from app.db.session import SessionLocal
from app.models.knowledge import KnowledgeEnrichmentJob, KnowledgeEntry
from app.services.knowledge_base_service import knowledge_base_service
from app.utils.time_utils import utc_now


class KnowledgeEnrichmentService:
    def claim_next_job(self, db: Session) -> KnowledgeEnrichmentJob | None:
        now = utc_now()
        job = (
            db.query(KnowledgeEnrichmentJob)
            .filter(
                KnowledgeEnrichmentJob.status.in_(("pending", "retry")),
                (
                    (KnowledgeEnrichmentJob.next_retry_at.is_(None))
                    | (KnowledgeEnrichmentJob.next_retry_at <= now)
                ),
            )
            .order_by(KnowledgeEnrichmentJob.id.asc())
            .first()
        )
        if job is None:
            return None
        job.status = "running"
        job.locked_at = now
        db.commit()
        db.refresh(job)
        return job

    def _complete_job(self, db: Session, job: KnowledgeEnrichmentJob) -> None:
        job.status = "completed"
        job.completed_at = utc_now()
        job.locked_at = None
        db.commit()

    def _retry_job(self, db: Session, job: KnowledgeEnrichmentJob, error_message: str) -> None:
        job.attempts = int(job.attempts or 0) + 1
        job.last_error = error_message
        job.locked_at = None
        if job.attempts >= (job.max_attempts or cai_dat.ENRICHMENT_JOB_MAX_RETRIES):
            job.status = "failed"
            job.completed_at = utc_now()
            db.commit()
            return

        job.status = "retry"
        backoff_seconds = cai_dat.ENRICHMENT_RATE_LIMIT_SECONDS * (2 ** max(0, job.attempts - 1))
        job.next_retry_at = utc_now() + timedelta(seconds=backoff_seconds)
        db.commit()

    def execute_job(self, job_id: int) -> bool:
        db = SessionLocal()
        try:
            job = db.query(KnowledgeEnrichmentJob).filter(KnowledgeEnrichmentJob.id == job_id).first()
            if job is None:
                return False

            entry = db.query(KnowledgeEntry).filter(KnowledgeEntry.id == job.knowledge_entry_id).first()
            if entry is None:
                self._retry_job(db, job, "Knowledge entry không tồn tại.")
                return False

            start_time = time.monotonic()
            from app.services.gemini_service import chuyen_gia

            result = chuyen_gia.lay_thong_tin_chuan(entry.label, entry.display_name)
            elapsed = time.monotonic() - start_time
            if elapsed > cai_dat.ENRICHMENT_JOB_TIMEOUT_SECONDS:
                self._retry_job(db, job, f"Enrichment timeout sau {elapsed:.2f}s")
                return False

            if not result:
                self._retry_job(db, job, "Gemini không trả về dữ liệu enrichment.")
                return False

            entry.description = result.get("description") or entry.description
            entry.treatment = result.get("treatment") or entry.treatment
            entry.display_name = result.get("name") or entry.display_name
            db.commit()
            self._complete_job(db, job)
            version = entry.version
            remaining_jobs = (
                db.query(KnowledgeEnrichmentJob)
                .join(KnowledgeEntry, KnowledgeEntry.id == KnowledgeEnrichmentJob.knowledge_entry_id)
                .filter(
                    KnowledgeEntry.version_id == version.id,
                    KnowledgeEnrichmentJob.status.in_(("pending", "running", "retry")),
                )
                .count()
            )
            if version.status == "draft" and remaining_jobs == 0:
                knowledge_base_service.activate_version(db, version)
            return True
        except Exception as error:
            if "job" in locals():
                self._retry_job(db, job, str(error))
            return False
        finally:
            db.close()

    def run_next_job(self) -> KnowledgeEnrichmentJob | None:
        db = SessionLocal()
        try:
            job = self.claim_next_job(db)
            job_id = job.id if job else None
        finally:
            db.close()
        if job_id is None:
            return None
        self.execute_job(job_id)
        db = SessionLocal()
        try:
            return db.query(KnowledgeEnrichmentJob).filter(KnowledgeEnrichmentJob.id == job_id).first()
        finally:
            db.close()

    def run_worker_loop(self, poll_seconds: int | None = None) -> None:
        interval = max(1, poll_seconds or cai_dat.ENRICHMENT_WORKER_POLL_SECONDS)
        print(f"[Worker] Knowledge enrichment worker started. Poll interval: {interval}s")
        while True:
            try:
                job = self.run_next_job()
                if job is None:
                    time.sleep(interval)
                    continue
                time.sleep(max(0, cai_dat.ENRICHMENT_RATE_LIMIT_SECONDS))
            except KeyboardInterrupt:
                print("[Worker] Received interrupt signal. Exiting.")
                raise
            except Exception as error:
                print(f"[Worker] Enrichment loop error: {error}")
                time.sleep(interval)


knowledge_enrichment_service = KnowledgeEnrichmentService()
