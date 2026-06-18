# BankAgent Engine - FeedbackSample Model

import uuid
from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import UUID

from ..database import Base


class FeedbackSample(Base):
    """Feedback sample model for model training"""
    __tablename__ = "feedback_samples"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    task_id = Column(UUID(as_uuid=True), ForeignKey("tasks.id"), nullable=False, index=True)
    document_snippet = Column(Text, nullable=False)
    ai_prediction = Column(Text, nullable=False)
    human_correction = Column(Text, nullable=False)
    rule_cited = Column(String(200))
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<FeedbackSample(id={self.id}, task_id={self.task_id})>"
