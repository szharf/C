# BankAgent Engine API - Task Management Endpoints

import uuid
from typing import List, Optional
from datetime import datetime

from fastapi import APIRouter, HTTPException, Query, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..models.task import Task
from ..services.orchestrator import orchestrator

router = APIRouter(prefix="/api/v1/tasks", tags=["tasks"])


# Request/Response Schemas
class TaskCreateRequest(BaseModel):
    """Request schema for creating a task"""
    workflow_id: str = Field(..., description="Workflow ID (e.g., 'c01_lc_review')")
    input_data: dict = Field(default_factory=dict, description="Input data for the workflow")
    created_by: Optional[str] = Field(None, description="Creator username")


class TaskResponse(BaseModel):
    """Response schema for task data"""
    id: str
    workflow_id: str
    status: str
    confidence: float
    fallback_type: str
    input_data: dict
    result_data: dict
    created_at: str
    updated_at: str
    created_by: Optional[str]

    class Config:
        from_attributes = True


class TaskListResponse(BaseModel):
    """Response schema for task list"""
    total: int
    page: int
    page_size: int
    items: List[TaskResponse]


# Endpoints
@router.post("", response_model=TaskResponse, status_code=201)
async def create_task(
    request: TaskCreateRequest,
    db: AsyncSession = Depends(get_db),
):
    """Create a new task"""
    # Create task record
    task = Task(
        workflow_id=request.workflow_id,
        input_data=request.input_data,
        created_by=request.created_by,
        status="pending",
    )

    db.add(task)
    await db.commit()
    await db.refresh(task)

    # Start workflow execution asynchronously
    # In production, use a background task queue (Celery/ARQ)
    # await orchestrator.execute_workflow(request.workflow_id, str(task.id), request.input_data)

    return _task_to_response(task)


@router.get("", response_model=TaskListResponse)
async def list_tasks(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Page size"),
    workflow_id: Optional[str] = Query(None, description="Filter by workflow ID"),
    status: Optional[str] = Query(None, description="Filter by status"),
    db: AsyncSession = Depends(get_db),
):
    """Get task list with pagination"""
    # Build query
    query = select(Task).order_by(Task.created_at.desc())

    if workflow_id:
        query = query.where(Task.workflow_id == workflow_id)
    if status:
        query = query.where(Task.status == status)

    # Get total count
    count_query = select(Task.id)
    if workflow_id:
        count_query = count_query.where(Task.workflow_id == workflow_id)
    if status:
        count_query = count_query.where(Task.status == status)

    # Execute query with pagination
    result = await db.execute(
        query.offset((page - 1) * page_size).limit(page_size)
    )
    tasks = result.scalars().all()

    # Get total count
    count_result = await db.execute(count_query)
    total = len(count_result.all())

    return TaskListResponse(
        total=total,
        page=page,
        page_size=page_size,
        items=[_task_to_response(task) for task in tasks],
    )


@router.get("/{task_id}", response_model=TaskResponse)
async def get_task(
    task_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get task details"""
    try:
        task_uuid = uuid.UUID(task_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid task ID format")

    result = await db.execute(select(Task).where(Task.id == task_uuid))
    task = result.scalar_one_or_none()

    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    return _task_to_response(task)


@router.get("/{task_id}/status")
async def get_task_status(
    task_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get task status (for polling)"""
    try:
        task_uuid = uuid.UUID(task_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid task ID format")

    result = await db.execute(select(Task).where(Task.id == task_uuid))
    task = result.scalar_one_or_none()

    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    return {
        "task_id": str(task.id),
        "status": task.status,
        "confidence": float(task.confidence) if task.confidence else 0,
        "fallback_type": task.fallback_type,
        "updated_at": task.updated_at.isoformat(),
    }


@router.delete("/{task_id}", status_code=204)
async def delete_task(
    task_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Delete a task (soft delete by setting status)"""
    try:
        task_uuid = uuid.UUID(task_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid task ID format")

    result = await db.execute(select(Task).where(Task.id == task_uuid))
    task = result.scalar_one_or_none()

    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    # Soft delete
    task.status = "deleted"
    await db.commit()

    return None


def _task_to_response(task: Task) -> TaskResponse:
    """Convert Task model to TaskResponse"""
    return TaskResponse(
        id=str(task.id),
        workflow_id=task.workflow_id,
        status=task.status,
        confidence=float(task.confidence) if task.confidence else 0.0,
        fallback_type=task.fallback_type,
        input_data=task.input_data or {},
        result_data=task.result_data or {},
        created_at=task.created_at.isoformat(),
        updated_at=task.updated_at.isoformat(),
        created_by=task.created_by,
    )
