# BankAgent Engine Operator SDK - RiskScanner Operator

import json
from typing import Dict, Any, List
import logging

from ..base_operator import BaseOperator, OperatorInput, OperatorOutput, FallbackType
from ..registry import register_operator
from ..schemas import RiskScannerInput, RiskScannerResult
from ...utils.deepseek_client import get_deepseek_client
from ...prompts import get_prompt

logger = logging.getLogger(__name__)


@register_operator
class RiskScanner(BaseOperator):
    """
    RiskScanner - Risk and compliance scanning operator.

    Scans entities against:
    - OFAC SDN List
    - UN Sanctions List
    - EU Sanctions List
    - Internal bank risk lists
    - Sensitive ports list
    """
    name = "RiskScanner"
    version = "1.0.0"
    description = "Entity risk scanning against sanctions lists"

    def __init__(self):
        self.llm = get_deepseek_client()
        self.prompt_template = get_prompt(operator_name="RiskScanner")

    async def execute(self, input_data: OperatorInput) -> OperatorOutput:
        """Execute risk scanning"""
        try:
            # Get input data
            parsed_documents = input_data.payload.get("parsed_documents", "")
            transaction_info = input_data.payload.get("transaction_info", "")
            sanction_lists = input_data.payload.get("sanction_lists", "")

            if not parsed_documents:
                return OperatorOutput(
                    task_id=input_data.task_id,
                    trace_id=input_data.trace_id,
                    result={"error": "No parsed documents provided for risk scanning"},
                    confidence=0.0,
                    fallback_type=FallbackType.HARD,
                )

            logger.info(f"🔍 RiskScanner: 分析解析后的文档 ({len(parsed_documents)} 字符)")

            # Call LLM
            response = await self.llm.generate(
                prompt=self.prompt_template,
                variables={
                    "parsed_documents": parsed_documents,
                    "transaction_info": transaction_info,
                    "sanction_lists": sanction_lists,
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
                hits = result.get("hits", [])
                risk_level = result.get("risk_level", "low")

                # Get max match score for sanction matching
                max_match_score = 0
                for hit in hits:
                    match_score = hit.get("match_score", 0)
                    if match_score > max_match_score:
                        max_match_score = match_score

                # Check if hard fallback should be triggered (95%+ sanction match)
                fallback_type = FallbackType.NONE
                if self.should_trigger_hard_fallback(sanction_match=max_match_score):
                    fallback_type = FallbackType.HARD
                elif risk_level == "high":
                    fallback_type = FallbackType.SOFT

                # Calculate confidence
                confidence = 100.0
                if risk_level == "critical":
                    confidence = 100.0
                elif risk_level == "high":
                    confidence = 98.0
                elif risk_level == "medium":
                    confidence = 90.0

                return OperatorOutput(
                    task_id=input_data.task_id,
                    trace_id=input_data.trace_id,
                    result=result,
                    confidence=confidence,
                    fallback_type=fallback_type,
                    cited_rules=["OFAC SDN List", "UN Sanctions", "EU Sanctions"],
                    audit_log={
                        "operator": self.name,
                        "version": self.version,
                        "risk_level": risk_level,
                        "hits_found": len(hits),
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
            logger.error(f"RiskScanner execution error: {e}")
            raise
