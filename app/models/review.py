# BankAgent Engine - HumanReview Model

import uuid
from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import UUID

from ..database import Base


class HumanReview(Base):
    """Human review record model"""
    __tablename__ = "human_reviews"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    task_id = Column(UUID(as_uuid=True), ForeignKey("tasks.id"), nullable=False, index=True)
    reviewer = Column(String(100), nullable=False)
    action = Column(String(20), nullable=False)  # confirm/modify/reject
    original_result = Column(Text)
    modified_result = Column(Text)
    comment = Column(Text)
    reviewed_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<HumanReview(id={self.id}, reviewer={self.reviewer}, action={self.action})>"
