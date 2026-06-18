# BankAgent Engine Operator SDK - SoftClauseDetector Operator

import json
from typing import Dict, Any, List
import logging

from ..base_operator import BaseOperator, OperatorInput, OperatorOutput, FallbackType
from ..registry import register_operator
from ..schemas import SoftClauseDetectorInput, SoftClauseDetectorResult
from ...utils.deepseek_client import get_deepseek_client
from ...prompts import get_prompt

logger = logging.getLogger(__name__)


@register_operator
class SoftClauseDetector(BaseOperator):
    """
    SoftClauseDetector - Soft clause detection operator.

    Identifies:
    - Approval-required clauses
    - Non-standard inspection certificates
    - Beneficiary-issued certificates
    - Other trap clauses
    """
    name = "SoftClauseDetector"
    version = "1.0.0"
    description = "Detect soft clause traps in LC terms"

    def __init__(self):
        self.llm = get_deepseek_client()
        self.prompt_template = get_prompt(operator_name="SoftClauseDetector")

    async def execute(self, input_data: OperatorInput) -> OperatorOutput:
        """Execute soft clause detection"""
        try:
            # Get input data
            lc_clauses = input_data.payload.get("lc_clauses", "")
            ucp_rules = input_data.payload.get("ucp_rules", "")

            if not lc_clauses:
                return OperatorOutput(
                    task_id=input_data.task_id,
                    trace_id=input_data.trace_id,
                    result={"error": "No LC clauses provided"},
                    confidence=0.0,
                    fallback_type=FallbackType.HARD,
                )

            # 构建 UCP600 规则库 section
            if ucp_rules:
                ucp_rules_section = f"""
**UCP600 相关规则：**
{ucp_rules}
"""
            else:
                # 使用默认说明
                ucp_rules_section = """
**UCP600 相关规则：**
- 信用证条款应符合 UCP600 精神
- 条款不应使受益人无法履行义务
"""

            # Call LLM
            response = await self.llm.generate(
                prompt=self.prompt_template,
                variables={
                    "lc_clauses": lc_clauses,
                    "ucp_rules_section": ucp_rules_section,
                    "ucp_rules": ucp_rules,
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
                soft_clauses = result.get("soft_clauses", [])
                fatal_count = result.get("fatal_count", 0)

                # Check if hard fallback should be triggered (fatal soft clause)
                fallback_type = FallbackType.NONE
                if self.should_trigger_hard_fallback(soft_clause_fatal=(fatal_count > 0)):
                    fallback_type = FallbackType.HARD
                elif len(soft_clauses) > 0:
                    fallback_type = FallbackType.SOFT

                # Calculate confidence
                confidence = 100.0
                if len(soft_clauses) > 0:
                    confidence = max(70, 100 - (len(soft_clauses) * 5))

                return OperatorOutput(
                    task_id=input_data.task_id,
                    trace_id=input_data.trace_id,
                    result=result,
                    confidence=round(confidence, 2),
                    fallback_type=fallback_type,
                    cited_rules=["ICC Soft Clause Guidance", "ISBP745"],
                    audit_log={
                        "operator": self.name,
                        "version": self.version,
                        "soft_clauses_found": len(soft_clauses),
                        "fatal_count": fatal_count,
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
            logger.error(f"SoftClauseDetector execution error: {e}")
            raise
