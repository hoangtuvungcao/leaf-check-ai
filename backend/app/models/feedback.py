from sqlalchemy import Column, Integer, String, Boolean, ForeignKey, DateTime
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
    is_verified = Column(Boolean, default=False)
    is_trained = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    report = relationship("Report", backref="feedbacks")
