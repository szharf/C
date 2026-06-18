# BankAgent Engine - TaskExecution Model

import uuid
from datetime import datetime
from sqlalchemy import Column, String, Text, DECIMAL, Integer, DateTime, ForeignKey, JSON
from sqlalchemy.dialects.postgresql import UUID, JSONB

from ..database import Base


class TaskExecution(Base):
    """Task execution log model"""
    __tablename__ = "task_executions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    task_id = Column(UUID(as_uuid=True), ForeignKey("tasks.id"), nullable=False, index=True)
    operator_name = Column(String(50), nullable=False)
    step_order = Column(Integer, nullable=False)
    input_data = Column(JSONB, default={})
    output_data = Column(JSONB, default={})
    confidence = Column(DECIMAL(5, 2))
    fallback_type = Column(String(10))
    error_message = Column(Text)
    started_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime)

    def __repr__(self):
        return f"<TaskExecution(id={self.id}, operator={self.operator_name})>"
