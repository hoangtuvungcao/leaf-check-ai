"""Bang tri thuc benh cay va queue enrichment noi dung."""

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.db.session import Base


class KnowledgeVersion(Base):
    __tablename__ = "knowledge_versions"

    id = Column(Integer, primary_key=True, index=True)
    version_tag = Column(String, nullable=False, unique=True, index=True)
    source = Column(String, nullable=False, default="seed_json")
    status = Column(String, nullable=False, default="active", index=True)
    notes = Column(Text, nullable=True)
    activated_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    entries = relationship(
        "KnowledgeEntry",
        back_populates="version",
        cascade="all, delete-orphan",
        order_by="KnowledgeEntry.id",
    )


class KnowledgeEntry(Base):
    __tablename__ = "knowledge_entries"

    id = Column(Integer, primary_key=True, index=True)
    version_id = Column(Integer, ForeignKey("knowledge_versions.id"), nullable=False, index=True)
    label = Column(String, nullable=False, index=True)
    plant_name = Column(String, nullable=True, index=True)
    disease_name = Column(String, nullable=True, index=True)
    display_name = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    treatment = Column(Text, nullable=True)
    source = Column(String, nullable=False, default="seed_json")
    status = Column(String, nullable=False, default="active", index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    version = relationship("KnowledgeVersion", back_populates="entries")
    enrichment_jobs = relationship(
        "KnowledgeEnrichmentJob",
        back_populates="entry",
        cascade="all, delete-orphan",
        order_by="KnowledgeEnrichmentJob.id",
    )


class KnowledgeEnrichmentJob(Base):
    __tablename__ = "knowledge_enrichment_jobs"

    id = Column(Integer, primary_key=True, index=True)
    knowledge_entry_id = Column(Integer, ForeignKey("knowledge_entries.id"), nullable=False, index=True)
    status = Column(String, nullable=False, default="pending", index=True)
    attempts = Column(Integer, nullable=False, default=0)
    max_attempts = Column(Integer, nullable=False, default=3)
    last_error = Column(Text, nullable=True)
    next_retry_at = Column(DateTime(timezone=True), nullable=True)
    locked_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    entry = relationship("KnowledgeEntry", back_populates="enrichment_jobs")
