# BankAgent Engine - Task Model

import uuid
from datetime import datetime
from sqlalchemy import Column, String, Text, DECIMAL, Integer, DateTime, JSON
from sqlalchemy.dialects.postgresql import UUID, JSONB

from ..database import Base


class Task(Base):
    """Task model for storing agent execution tasks"""
    __tablename__ = "tasks"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workflow_id = Column(String(50), nullable=False, index=True)
    status = Column(
        String(20),
        nullable=False,
        default="pending",
        index=True,
    )  # pending/running/completed/failed/blocked
    confidence = Column(DECIMAL(5, 2), default=0)
    fallback_type = Column(String(10), default="none")  # none/soft/hard
    input_data = Column(JSONB, default={})
    result_data = Column(JSONB, default={})
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = Column(String(100))

    def __repr__(self):
        return f"<Task(id={self.id}, workflow_id={self.workflow_id}, status={self.status})>"
