from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from sqlalchemy.orm import Session

from app.core.config import cai_dat
from app.models.report import Report
from app.models.user import User
from app.schemas.response import DiseaseResult
from app.services.ai_service import bo_phan_loai
from app.utils.data_utils import normalize_image_bytes, persist_normalized_image_bytes


@dataclass
class DiagnosisRun:
    result: DiseaseResult
    stored_image_path: Path
    image_url: str
    started_at: float
    report: Optional[Report] = None


class DiagnosisService:
    def analyze_image_bytes(
        self,
        image_bytes: bytes,
        *,
        source: str,
        confidence_threshold: float,
        upload_dir: Path,
    ) -> DiagnosisRun:
        started_at = time.time()
        normalized_image_bytes = normalize_image_bytes(
            image_bytes,
            max_bytes=cai_dat.MAX_UPLOAD_IMAGE_BYTES,
            max_dimension=cai_dat.MAX_IMAGE_DIMENSION,
        )
        stored_image_path = persist_normalized_image_bytes(
            normalized_image_bytes,
            upload_dir,
            source=source,
        )
        result = bo_phan_loai.du_doan(
            normalized_image_bytes,
            confidence_threshold=confidence_threshold,
        )
        image_url = f"/static/uploads/{stored_image_path.name}"
        result.image_url = image_url
        return DiagnosisRun(
            result=result,
            stored_image_path=stored_image_path,
            image_url=image_url,
            started_at=started_at,
        )

    def save_report(
        self,
        db: Session,
        run: DiagnosisRun,
        *,
        current_user: Optional[User] = None,
        treatment_summary: Optional[str] = None,
    ) -> DiagnosisRun:
        report = Report(
            image_path=run.image_url,
            disease_name=run.result.name,
            confidence=run.result.confidence,
            treatment_summary=treatment_summary or run.result.treatment,
            user_id=current_user.id if current_user else None,
            yolo_time=run.result.yolo_time,
            total_time=round(time.time() - run.started_at, 3),
        )
        db.add(report)
        db.commit()
        db.refresh(report)
        run.report = report
        run.result.report_id = report.id
        run.result.total_time = report.total_time
        return run


diagnosis_service = DiagnosisService()
