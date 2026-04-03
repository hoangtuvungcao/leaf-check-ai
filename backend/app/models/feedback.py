"""Bang feedback/correction de dua vao review queue truoc khi train."""

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.db.session import Base


class Feedback(Base):
    __tablename__ = "feedbacks"

    id = Column(Integer, primary_key=True, index=True)
    report_id = Column(Integer, ForeignKey("reports.id"), nullable=True)
    image_path = Column(String, nullable=False)
    ai_prediction = Column(String, nullable=True)
    user_correction = Column(String, nullable=False)
    plant_name = Column(String, nullable=True, index=True)
    disease_name = Column(String, nullable=True, index=True)
    class_label = Column(String, nullable=True, index=True)
    status = Column(String, nullable=False, default="pending", index=True)
    review_note = Column(Text, nullable=True)
    reviewed_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    trained_run_id = Column(Integer, ForeignKey("training_runs.id"), nullable=True)
    trained_at = Column(DateTime(timezone=True), nullable=True)
    is_verified = Column(Boolean, default=False)
    is_trained = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    report = relationship("Report", backref="feedbacks")
    reviewer = relationship("User", foreign_keys=[reviewed_by_user_id])
    dataset_contribution = relationship("DatasetContribution", back_populates="feedback", uselist=False)
