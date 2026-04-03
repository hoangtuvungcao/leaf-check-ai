"""Cac bang DB phuc vu training worker va lifecycle cua training run."""

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.db.session import Base


class TrainingRun(Base):
    __tablename__ = "training_runs"

    id = Column(Integer, primary_key=True, index=True)
    status = Column(String, nullable=False, default="queued", index=True)
    trigger_source = Column(String, nullable=False, default="manual")
    requested_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    requested_at = Column(DateTime(timezone=True), server_default=func.now())
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    cancel_requested = Column(Boolean, default=False, nullable=False)
    progress = Column(Float, nullable=False, default=0.0)
    current_stage = Column(String, nullable=True)
    summary = Column(Text, nullable=True)
    error_message = Column(Text, nullable=True)
    epochs = Column(Integer, nullable=True)
    batch_size = Column(Integer, nullable=True)
    report_path = Column(String, nullable=True)
    model_path = Column(String, nullable=True)

    requested_by = relationship("User")
    artifacts = relationship(
        "TrainingArtifact",
        back_populates="run",
        cascade="all, delete-orphan",
        order_by="TrainingArtifact.id",
    )
    events = relationship(
        "TrainingEvent",
        back_populates="run",
        cascade="all, delete-orphan",
        order_by="TrainingEvent.id",
    )


class TrainingArtifact(Base):
    __tablename__ = "training_artifacts"

    id = Column(Integer, primary_key=True, index=True)
    run_id = Column(Integer, ForeignKey("training_runs.id"), nullable=False, index=True)
    artifact_type = Column(String, nullable=False, index=True)
    path = Column(String, nullable=False)
    metadata_json = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    run = relationship("TrainingRun", back_populates="artifacts")


class TrainingEvent(Base):
    __tablename__ = "training_events"

    id = Column(Integer, primary_key=True, index=True)
    run_id = Column(Integer, ForeignKey("training_runs.id"), nullable=False, index=True)
    level = Column(String, nullable=False, default="info")
    message = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)

    run = relationship("TrainingRun", back_populates="events")
