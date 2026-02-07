from sqlalchemy import Column, Integer, String, Float, DateTime, Text, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.db.session import Base

class Report(Base):
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, index=True)
    image_path = Column(String, nullable=False)
    disease_name = Column(String, nullable=False, index=True)
    confidence = Column(Float, nullable=True)
    treatment_summary = Column(Text, nullable=True, index=True)
    is_incorrect = Column(Integer, default=0)
    correction_label = Column(String, nullable=True)
    yolo_time = Column(Float, nullable=True)
    total_time = Column(Float, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    owner = relationship("User", back_populates="reports")
