# BankAgent Engine Operator SDK - SanctionGuard Operator

import json
from typing import Dict, Any, List
import logging

from ..base_operator import BaseOperator, OperatorInput, OperatorOutput, FallbackType
from ..registry import register_operator
from ..schemas import SanctionGuardInput, SanctionGuardResult
from ...utils.deepseek_client import get_deepseek_client
from ...prompts import get_prompt

logger = logging.getLogger(__name__)


@register_operator
class SanctionGuard(BaseOperator):
    """
    SanctionGuard - Hard fallback sanction guard operator.

    This operator performs:
    - Pre-check sanction list validation
    - 100% exact match = hard block
    - 95%+ fuzzy match = hard block
    - MUST be placed at the beginning of workflow
    """
    name = "SanctionGuard"
    version = "1.0.0"
    description = "Pre-check sanction guard with hard fallback"

    def __init__(self):
        self.llm = get_deepseek_client()
        self.prompt_template = get_prompt(operator_name="SanctionGuard")

    async def execute(self, input_data: OperatorInput) -> OperatorOutput:
        """Execute sanction guard check"""
        try:
            # Get input data
            sanction_lists_text = input_data.payload.get("sanction_lists", "")
            parsed_documents = input_data.payload.get("parsed_documents", "")

            if not parsed_documents:
                return OperatorOutput(
                    task_id=input_data.task_id,
                    trace_id=input_data.trace_id,
                    result={"error": "No parsed documents provided for screening"},
                    confidence=0.0,
                    fallback_type=FallbackType.HARD,
                )

            logger.info(f"🛡️  SanctionGuard: 分析解析后的文档 ({len(parsed_documents)} 字符)")
            logger.info(f"🛡️  SanctionGuard: 制裁名单 ({len(sanction_lists_text)} 字符)")

            # Call LLM
            response = await self.llm.generate(
                prompt=self.prompt_template,
                variables={
                    "sanction_lists": sanction_lists_text,
                    "parsed_documents": parsed_documents,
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
                blocked = result.get("blocked", False)
                hit_details = result.get("hit_details", [])

                # Get max match score
                max_match_score = 0
                for hit in hit_details:
                    match_score = hit.get("match_score", 0)
                    if match_score > max_match_score:
                        max_match_score = match_score

                # Check if hard fallback should be triggered (95%+ sanction match)
                fallback_type = FallbackType.NONE
                if self.should_trigger_hard_fallback(sanction_match=max_match_score):
                    fallback_type = FallbackType.HARD

                return OperatorOutput(
                    task_id=input_data.task_id,
                    trace_id=input_data.trace_id,
                    result=result,
                    confidence=100.0 if blocked else 98.0,
                    fallback_type=fallback_type,
                    cited_rules=["OFAC", "UN", "EU Sanctions"],
                    audit_log={
                        "operator": self.name,
                        "version": self.version,
                        "blocked": blocked,
                        "hits_found": len(hit_details),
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
            logger.error(f"SanctionGuard execution error: {e}")
            raise
