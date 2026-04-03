"""Bang quan ly dong gop dataset va review queue."""

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.db.session import Base


class DatasetContribution(Base):
    __tablename__ = "dataset_contributions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    report_id = Column(Integer, ForeignKey("reports.id"), nullable=True)
    feedback_id = Column(Integer, ForeignKey("feedbacks.id"), nullable=True)
    file_path = Column(String, nullable=False)
    approved_file_path = Column(String, nullable=True)
    plant_name = Column(String, nullable=True, index=True)
    disease_name = Column(String, nullable=True, index=True)
    class_label = Column(String, nullable=True, index=True)
    source = Column(String, nullable=True, index=True)
    description = Column(Text, nullable=True)
    status = Column(String, default="pending")
    review_note = Column(Text, nullable=True)
    reviewed_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    trained_run_id = Column(Integer, ForeignKey("training_runs.id"), nullable=True)
    trained_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    owner = relationship("User", foreign_keys=[user_id], back_populates="datasets")
    reviewer = relationship("User", foreign_keys=[reviewed_by_user_id])
    report = relationship("Report")
    feedback = relationship("Feedback", back_populates="dataset_contribution", uselist=False)
    training_run = relationship("TrainingRun")
