# BankAgent Engine API - Review Endpoints

import uuid
from typing import Optional

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..models.task import Task
from ..models.review import HumanReview
from ..services.orchestrator import orchestrator

router = APIRouter(prefix="/api/v1/review", tags=["review"])


# Request/Response Schemas
class ReviewSubmitRequest(BaseModel):
    """Request schema for submitting a review task"""
    workflow_id: str = Field(..., description="Workflow ID")
    document_package: list = Field(..., description="Document files")
    swift_text: str = Field(..., description="LC SWIFT message text")
    entities: Optional[list] = Field(default_factory=list, description="Entities for sanction check")


class ReviewSubmitResponse(BaseModel):
    """Response for review submission"""
    task_id: str
    status: str
    message: str


class ReviewProgressResponse(BaseModel):
    """Response for review progress"""
    task_id: str
    status: str
    current_step: str
    confidence: float
    fallback_type: str
    completed_steps: list
    total_steps: int


class HumanReviewRequest(BaseModel):
    """Request schema for human review"""
    action: str = Field(..., description="Action: confirm/modify/reject")
    comment: Optional[str] = Field(None, description="Review comment")
    modified_result: Optional[str] = Field(None, description="Modified result if action=modify")


class ReviewReportResponse(BaseModel):
    """Response for review report"""
    task_id: str
    report_markdown: str
    report_html: str
    highlights: list
    summary: str


# Endpoints
@router.post("/submit", response_model=ReviewSubmitResponse, status_code=201)
async def submit_review(
    request: ReviewSubmitRequest,
    db: AsyncSession = Depends(get_db),
):
    """Submit a new review task"""
    # Create task
    task = Task(
        workflow_id="c01_lc_review",
        input_data={
            "document_package": request.document_package,
            "swift_text": request.swift_text,
            "entities": request.entities or [],
        },
        status="pending",
    )

    db.add(task)
    await db.commit()
    await db.refresh(task)

    # Start workflow execution
    try:
        result = await orchestrator.execute_workflow(
            "c01_lc_review",
            str(task.id),
            task.input_data,
        )

        # Update task with result
        task.status = result.get("status", "completed")
        task.confidence = result.get("confidence", 0)
        task.fallback_type = result.get("fallback_type", "none")
        task.result_data = {
            "final_report": result.get("final_report", ""),
            "discrepancies": result.get("discrepancies", []),
            "risk_report": result.get("risk_report", {}),
        }
        await db.commit()

    except Exception as e:
        task.status = "failed"
        task.result_data = {"error": str(e)}
        await db.commit()
        raise

    return ReviewSubmitResponse(
        task_id=str(task.id),
        status=task.status,
        message="Review completed successfully",
    )


@router.get("/{task_id}/progress", response_model=ReviewProgressResponse)
async def get_review_progress(
    task_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get review execution progress"""
    try:
        task_uuid = uuid.UUID(task_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid task ID format")

    result = await db.execute(select(Task).where(Task.id == task_uuid))
    task = result.scalar_one_or_none()

    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    # Determine completed steps
    result_data = task.result_data or {}
    completed_steps = []
    if task.documents:
        completed_steps.append("parsing")
    if task.lc_rules:
        completed_steps.append("rule_extraction")
    if result_data.get("discrepancies"):
        completed_steps.extend(["validation", "risk_check"])
    if result_data.get("final_report"):
        completed_steps.append("report_generation")

    total_steps = 8  # Total steps in C01 workflow

    return ReviewProgressResponse(
        task_id=str(task.id),
        status=task.status,
        current_step=completed_steps[-1] if completed_steps else "pending",
        confidence=float(task.confidence) if task.confidence else 0,
        fallback_type=task.fallback_type,
        completed_steps=completed_steps,
        total_steps=total_steps,
    )


@router.post("/{task_id}/review")
async def submit_human_review(
    task_id: str,
    request: HumanReviewRequest,
    db: AsyncSession = Depends(get_db),
):
    """Submit human review for a task"""
    try:
        task_uuid = uuid.UUID(task_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid task ID format")

    result = await db.execute(select(Task).where(Task.id == task_uuid))
    task = result.scalar_one_or_none()

    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    # Create review record
    review = HumanReview(
        task_id=task.id,
        reviewer="system",  # In production, get from auth
        action=request.action,
        original_result=str(task.result_data),
        modified_result=request.modified_result,
        comment=request.comment,
    )

    db.add(review)
    await db.commit()

    # Update task status based on action
    if request.action == "confirm":
        task.status = "confirmed"
    elif request.action == "modify":
        task.status = "modified"
    elif request.action == "reject":
        task.status = "rejected"

    await db.commit()

    return {
        "task_id": str(task.id),
        "status": task.status,
        "message": f"Review {request.action} recorded successfully",
    }


@router.get("/{task_id}/report", response_model=ReviewReportResponse)
async def get_review_report(
    task_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get the review report for a task"""
    try:
        task_uuid = uuid.UUID(task_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid task ID format")

    result = await db.execute(select(Task).where(Task.id == task_uuid))
    task = result.scalar_one_or_none()

    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    result_data = task.result_data or {}

    # Generate report if not already generated
    if not result_data.get("final_report"):
        # Return empty report structure
        return ReviewReportResponse(
            task_id=str(task.id),
            report_markdown="# 报告生成中\n\n请稍候...",
            report_html="<p>报告生成中...</p>",
            highlights=[],
            summary="报告正在生成中",
        )

    return ReviewReportResponse(
        task_id=str(task.id),
        report_markdown=result_data.get("final_report", ""),
        report_html=result_data.get("report_html", ""),
        highlights=result_data.get("highlights", []),
        summary=result_data.get("summary", ""),
    )
