from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.config import cai_dat
from app.models.setting import SystemSetting


@dataclass
class EffectiveSystemSettings:
    confidence_threshold: float
    auto_train_enabled: bool
    training_interval_hours: int
    epochs: int
    batch_size: int


class SettingsService:
    def get_or_create(self, db: Session) -> SystemSetting:
        settings = db.query(SystemSetting).first()
        if settings:
            return settings

        settings = SystemSetting(
            confidence_threshold=cai_dat.DEFAULT_CONFIDENCE_THRESHOLD,
            auto_train_enabled=cai_dat.DEFAULT_AUTO_TRAIN_ENABLED,
            training_interval_hours=cai_dat.DEFAULT_TRAINING_INTERVAL_HOURS,
            epochs=cai_dat.DEFAULT_EPOCHS,
            batch_size=cai_dat.DEFAULT_BATCH_SIZE,
        )
        db.add(settings)
        db.commit()
        db.refresh(settings)
        return settings

    def get_effective(self, db: Session) -> EffectiveSystemSettings:
        settings = self.get_or_create(db)
        return EffectiveSystemSettings(
            confidence_threshold=float(
                settings.confidence_threshold
                if settings.confidence_threshold is not None
                else cai_dat.DEFAULT_CONFIDENCE_THRESHOLD
            ),
            auto_train_enabled=bool(
                settings.auto_train_enabled
                if settings.auto_train_enabled is not None
                else cai_dat.DEFAULT_AUTO_TRAIN_ENABLED
            ),
            training_interval_hours=max(
                1,
                int(
                    settings.training_interval_hours
                    if settings.training_interval_hours is not None
                    else cai_dat.DEFAULT_TRAINING_INTERVAL_HOURS
                ),
            ),
            epochs=max(
                1,
                int(settings.epochs if settings.epochs is not None else cai_dat.DEFAULT_EPOCHS),
            ),
            batch_size=max(
                1,
                int(settings.batch_size if settings.batch_size is not None else cai_dat.DEFAULT_BATCH_SIZE),
            ),
        )


settings_service = SettingsService()
