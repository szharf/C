# BankAgent Engine Workflow Loader

import yaml
from pathlib import Path
from typing import Dict, Any, List, Optional
import logging

from ..operator_sdk import get_operator

logger = logging.getLogger(__name__)


class WorkflowLoader:
    """Load and parse workflow YAML definitions"""

    def __init__(self, workflow_dir: str = "app/workflows"):
        self.workflow_dir = Path(workflow_dir)

    def load(self, workflow_id: str) -> Dict[str, Any]:
        """
        Load workflow definition from YAML file.

        Args:
            workflow_id: Workflow identifier (e.g., "c01_lc_review")

        Returns:
            Parsed workflow definition dict
        """
        workflow_file = self.workflow_dir / f"{workflow_id}.yaml"

        if not workflow_file.exists():
            raise FileNotFoundError(f"Workflow file not found: {workflow_file}")

        with open(workflow_file, "r", encoding="utf-8") as f:
            workflow_def = yaml.safe_load(f)

        # Validate workflow
        self._validate_workflow(workflow_def)

        logger.info(f"Loaded workflow: {workflow_id}")
        return workflow_def

    def _validate_workflow(self, workflow_def: Dict[str, Any]) -> None:
        """Validate workflow definition"""
        required_fields = ["workflow_id", "name", "version", "steps"]
        for field in required_fields:
            if field not in workflow_def:
                raise ValueError(f"Missing required field: {field}")

        # Validate all operators are registered
        for step in workflow_def.get("steps", []):
            if "parallel" in step:
                for parallel_step in step["parallel"]:
                    operator_name = parallel_step.get("operator")
                    if operator_name and not get_operator(operator_name):
                        logger.warning(f"Operator not registered: {operator_name}")
            else:
                operator_name = step.get("operator")
                if operator_name and not get_operator(operator_name):
                    logger.warning(f"Operator not registered: {operator_name}")

    def list_workflows(self) -> List[str]:
        """List all available workflow IDs"""
        workflows = []
        for yaml_file in self.workflow_dir.glob("*.yaml"):
            workflow_id = yaml_file.stem
            workflows.append(workflow_id)
        return workflows

    def get_workflow_info(self, workflow_id: str) -> Optional[Dict[str, Any]]:
        """Get workflow information without loading full definition"""
        workflow_def = self.load(workflow_id)
        return {
            "workflow_id": workflow_def.get("workflow_id"),
            "name": workflow_def.get("name"),
            "version": workflow_def.get("version"),
            "description": workflow_def.get("description"),
            "steps_count": len(workflow_def.get("steps", [])),
        }


# Global workflow loader instance
workflow_loader = WorkflowLoader()
