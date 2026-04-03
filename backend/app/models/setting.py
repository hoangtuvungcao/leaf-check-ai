from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime
from sqlalchemy.sql import func
from app.db.session import Base
from app.core.config import cai_dat

class SystemSetting(Base):
    __tablename__ = "system_settings"

    id = Column(Integer, primary_key=True, index=True)
    confidence_threshold = Column(Float, default=cai_dat.DEFAULT_CONFIDENCE_THRESHOLD)
    auto_train_enabled = Column(Boolean, default=cai_dat.DEFAULT_AUTO_TRAIN_ENABLED)
    training_interval_hours = Column(Integer, default=cai_dat.DEFAULT_TRAINING_INTERVAL_HOURS)
    epochs = Column(Integer, default=cai_dat.DEFAULT_EPOCHS)
    batch_size = Column(Integer, default=cai_dat.DEFAULT_BATCH_SIZE)
    last_trained_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
