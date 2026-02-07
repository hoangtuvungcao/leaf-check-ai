from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime
from sqlalchemy.sql import func
from app.db.session import Base

class SystemSetting(Base):
    __tablename__ = "system_settings"

    id = Column(Integer, primary_key=True, index=True)
    confidence_threshold = Column(Float, default=0.7)
    auto_train_enabled = Column(Boolean, default=True)
    training_interval_hours = Column(Integer, default=24)
    epochs = Column(Integer, default=50)
    batch_size = Column(Integer, default=16)
    last_trained_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
