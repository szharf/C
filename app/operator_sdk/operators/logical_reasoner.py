# BankAgent Engine Operator SDK - LogicalReasoner Operator

import json
from typing import Dict, Any, List
import logging

from ..base_operator import BaseOperator, OperatorInput, OperatorOutput, FallbackType
from ..registry import register_operator
from ..schemas import LogicalReasonerInput, LogicalReasonerResult
from ...utils.deepseek_client import get_deepseek_client
from ...prompts import get_prompt

logger = logging.getLogger(__name__)


@register_operator
class LogicalReasoner(BaseOperator):
    """
    LogicalReasoner - Logical reasoning operator.

    Performs:
    - Date logic validation (UCP600 Article 14)
    - Amount logic validation (UCP600 Article 30)
    - Built-in UCP600 rule checks
    """
    name = "LogicalReasoner"
    version = "1.0.0"
    description = "Logical reasoning with UCP600 rules"

    def __init__(self):
        self.llm = get_deepseek_client()
        self.prompt_template = get_prompt(operator_name="LogicalReasoner")

    async def execute(self, input_data: OperatorInput) -> OperatorOutput:
        """Execute logical reasoning"""
        try:
            # Get input data
            date_info = input_data.payload.get("date_info", "")
            amount_info = input_data.payload.get("amount_info", "")
            quantity_info = input_data.payload.get("quantity_info", "")

            if not any([date_info, amount_info, quantity_info]):
                return OperatorOutput(
                    task_id=input_data.task_id,
                    trace_id=input_data.trace_id,
                    result={"error": "No reasoning info provided"},
                    confidence=0.0,
                    fallback_type=FallbackType.HARD,
                )

            # Call LLM
            response = await self.llm.generate(
                prompt=self.prompt_template,
                variables={
                    "date_info": date_info,
                    "amount_info": amount_info,
                    "quantity_info": quantity_info,
                },
                response_format={"type": "json_object"},
                operator_name=self.name,
            )

            # Parse result
            try:
                # Check if response is already a dict (from DeepSeekClient) or needs parsing
                if isinstance(response, dict):
                    result = response
                elif isinstance(response, str):
                    result = json.loads(response)
                else:
                    result = {"error": f"Unexpected response type: {type(response)}"}
                is_valid = result.get("is_valid", True)
                warnings = result.get("warnings", [])

                # Determine fallback based on warnings
                fallback_type = FallbackType.NONE
                error_count = len([w for w in warnings if w.get("severity") == "error"])
                warning_count = len([w for w in warnings if w.get("severity") == "warning"])

                if error_count > 0:
                    fallback_type = FallbackType.HARD
                elif warning_count > 0:
                    fallback_type = FallbackType.SOFT

                # Calculate confidence
                confidence = 100.0
                if warnings:
                    confidence = max(60, 100 - (len(warnings) * 5))

                return OperatorOutput(
                    task_id=input_data.task_id,
                    trace_id=input_data.trace_id,
                    result=result,
                    confidence=round(confidence, 2),
                    fallback_type=fallback_type,
                    cited_rules=["UCP600 第14条", "UCP600 第30条"],
                    audit_log={
                        "operator": self.name,
                        "version": self.version,
                        "is_valid": is_valid,
                        "warnings_count": len(warnings),
                    },
                )

            except json.JSONDecodeError as e:
                return OperatorOutput(
                    task_id=input_data.task_id,
                    trace_id=input_data.trace_id,
                    result={"error": f"Failed to parse LLM response: {e}"},
                    confidence=0.0,
                    fallback_type=FallbackType.SOFT,
                )

        except Exception as e:
            logger.error(f"LogicalReasoner execution error: {e}")
            raise
