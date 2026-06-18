# BankAgent Engine API - Configuration Endpoints

from fastapi import APIRouter
from typing import List, Dict

from ..workflows.loader import workflow_loader
from ..operator_sdk import list_operators_info

router = APIRouter(prefix="/api/v1/config", tags=["config"])


@router.get("/workflows")
async def list_workflows():
    """List all available workflows"""
    workflow_ids = workflow_loader.list_workflows()
    workflows = []

    for workflow_id in workflow_ids:
        info = workflow_loader.get_workflow_info(workflow_id)
        if info:
            workflows.append(info)

    return {
        "workflows": workflows,
        "total": len(workflows),
    }


@router.get("/workflows/{workflow_id}")
async def get_workflow(workflow_id: str):
    """Get workflow details"""
    try:
        workflow_def = workflow_loader.load(workflow_id)
        return {
            "workflow_id": workflow_def.get("workflow_id"),
            "name": workflow_def.get("name"),
            "version": workflow_def.get("version"),
            "description": workflow_def.get("description"),
            "steps": workflow_def.get("steps", []),
            "fallback": workflow_def.get("fallback", {}),
            "traffic_light": workflow_def.get("traffic_light", {}),
        }
    except FileNotFoundError:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail=f"Workflow not found: {workflow_id}")


@router.get("/operators")
async def list_operators():
    """List all registered operators"""
    operators = list_operators_info()
    return {
        "operators": operators,
        "total": len(operators),
    }


@router.get("/status")
async def get_system_status():
    """Get system status"""
    import sys
    import platform

    return {
        "status": "healthy",
        "version": "1.0.0",
        "environment": "development",
        "python_version": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "platform": platform.system(),
        "langraph_available": True,
        "workflows_count": len(workflow_loader.list_workflows()),
        "operators_count": len(list_operators_info()),
    }
