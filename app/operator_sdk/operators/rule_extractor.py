# BankAgent Engine Operator SDK - RuleExtractor Operator

import json
from typing import Dict, Any, List
import logging

from ..base_operator import BaseOperator, OperatorInput, OperatorOutput, FallbackType
from ..registry import register_operator
from ..schemas import RuleExtractorInput, RuleExtractorResult
from ...utils.deepseek_client import get_deepseek_client
from ...prompts import get_prompt

logger = logging.getLogger(__name__)


@register_operator
class RuleExtractor(BaseOperator):
    """
    RuleExtractor - LC rule extraction operator.

    Parses SWIFT MT700/MT707 messages and extracts structured LC rules.
    """
    name = "RuleExtractor"
    version = "1.0.0"
    description = "Parse SWIFT messages and extract LC rules"

    def __init__(self):
        self.llm = get_deepseek_client()
        self.prompt_template = get_prompt(operator_name="RuleExtractor")

    async def execute(self, input_data: OperatorInput) -> OperatorOutput:
        """Execute rule extraction"""
        try:
            # Get SWIFT text from input (support both key names for compatibility)
            swift_text = input_data.payload.get("swift_text") or input_data.payload.get("mt700_message", "")

            if not swift_text:
                return OperatorOutput(
                    task_id=input_data.task_id,
                    trace_id=input_data.trace_id,
                    result={"error": "No SWIFT text provided"},
                    confidence=0.0,
                    fallback_type=FallbackType.HARD,
                )

            # Call LLM
            response = await self.llm.generate(
                prompt=self.prompt_template,
                variables={"lc_text": swift_text},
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

                return OperatorOutput(
                    task_id=input_data.task_id,
                    trace_id=input_data.trace_id,
                    result=result,
                    confidence=95.0,
                    fallback_type=FallbackType.NONE,
                    cited_rules=["UCP600", "ISBP745"],
                    audit_log={
                        "operator": self.name,
                        "version": self.version,
                        "lc_number": result.get("lc_number", "N/A"),
                        "rules_extracted": len(result.get("rules", [])),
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
            logger.error(f"RuleExtractor execution error: {e}")
            raise
