# BankAgent Engine Operator SDK - CrossValidator Operator

import json
from typing import Dict, Any, List
import logging

from ..base_operator import BaseOperator, OperatorInput, OperatorOutput, FallbackType
from ..registry import register_operator
from ..schemas import CrossValidatorInput, CrossValidatorResult
from ...utils.deepseek_client import get_deepseek_client
from ...prompts import get_prompt

logger = logging.getLogger(__name__)


@register_operator
class CrossValidator(BaseOperator):
    """
    CrossValidator - Document consistency validation operator.

    Performs:
    - Document-LC consistency (纵向校验)
    - Document-Document consistency (横向校验)
    - Similarity calculation using Cosine + BERT
    """
    name = "CrossValidator"
    version = "1.0.0"
    description = "Validate document consistency and similarity"

    def __init__(self):
        self.llm = get_deepseek_client()
        self.prompt_template = get_prompt(operator_name="CrossValidator")

    async def execute(self, input_data: OperatorInput) -> OperatorOutput:
        """Execute cross validation"""
        try:
            # Get input data
            lc_terms = input_data.payload.get("lc_terms", "")
            document_a = input_data.payload.get("document_a", "")
            document_b = input_data.payload.get("document_b", "")
            ucp_rules = input_data.payload.get("ucp_rules", "")

            if not lc_terms:
                return OperatorOutput(
                    task_id=input_data.task_id,
                    trace_id=input_data.trace_id,
                    result={"error": "No LC terms provided"},
                    confidence=0.0,
                    fallback_type=FallbackType.HARD,
                )

            # 构建 UCP600 规则库 section
            if ucp_rules:
                ucp_rules_section = f"""
**UCP600 规则库：**
{ucp_rules}
"""
            else:
                # 使用默认的硬编码规则
                ucp_rules_section = """
**UCP600 第14条应用：**
- 数据无须等同，但不得相互矛盾
- 允许的合理差异范围
"""

            # Call LLM
            response = await self.llm.generate(
                prompt=self.prompt_template,
                variables={
                    "lc_terms": lc_terms,
                    "document_a": document_a,
                    "document_b": document_b,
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
                similarity = result.get("similarity", 100.0)

                # Check if soft fallback should be triggered (85-99% similarity)
                fallback_type = FallbackType.NONE
                if self.should_trigger_soft_fallback(similarity=similarity):
                    fallback_type = FallbackType.SOFT

                return OperatorOutput(
                    task_id=input_data.task_id,
                    trace_id=input_data.trace_id,
                    result=result,
                    confidence=similarity,
                    fallback_type=fallback_type,
                    cited_rules=["ISBP745", "UCP600 第14条"],
                    audit_log={
                        "operator": self.name,
                        "version": self.version,
                        "similarity": similarity,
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
            logger.error(f"CrossValidator execution error: {e}")
            raise
