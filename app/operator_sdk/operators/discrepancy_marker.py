# BankAgent Engine Operator SDK - DiscrepancyMarker Operator

import json
from typing import Dict, Any, List
import logging

from ..base_operator import BaseOperator, OperatorInput, OperatorOutput, FallbackType
from ..registry import register_operator
from ..schemas import DiscrepancyMarkerInput, DiscrepancyMarkerResult
from ...utils.deepseek_client import get_deepseek_client
from ...prompts import get_prompt

logger = logging.getLogger(__name__)


@register_operator
class DiscrepancyMarker(BaseOperator):
    """
    DiscrepancyMarker - Discrepancy marking operator.

    Marks discrepancies with:
    - UCP600/ISBP745 rule references
    - Fix suggestions
    - Severity classification
    """
    name = "DiscrepancyMarker"
    version = "1.0.0"
    description = "Mark discrepancies with rule references"

    def __init__(self):
        self.llm = get_deepseek_client()
        self.prompt_template = get_prompt(operator_name="DiscrepancyMarker")

    async def execute(self, input_data: OperatorInput) -> OperatorOutput:
        """Execute discrepancy marking"""
        try:
            # Get input data
            lc_requirements = input_data.payload.get("lc_requirements", "")
            actual_documents = input_data.payload.get("actual_documents", "")
            ucp_rules = input_data.payload.get("ucp_rules", "")

            if not lc_requirements or not actual_documents:
                return OperatorOutput(
                    task_id=input_data.task_id,
                    trace_id=input_data.trace_id,
                    result={"error": "Missing LC requirements or actual documents"},
                    confidence=0.0,
                    fallback_type=FallbackType.HARD,
                )

            # 构建 UCP600/ISBP745 规则库 section
            if ucp_rules:
                ucp_rules_section = f"""
**UCP600/ISBP745 规则库：**
{ucp_rules}
"""
            else:
                # 使用默认的硬编码规则
                ucp_rules_section = """
**不符点分类（UCP600/ISBP745）：**

1. 数据不符
   - 单证数据与信用证要求不一致
   - 单证之间数据矛盾

2. 时间不符
   - 装运期超期
   - 交单期超期
   - 有效期过期

3. 单证不符
   - 缺少必需单证
   - 单证份数不足
   - 单证格式不符

4. 签署不符
   - 缺少必要签署
   - 签署人身份不符

5. 其他不符
   - 条款违反
   - 规则违反

**不符点严重程度：**
- Critical（严重）：导致拒付的不符点
- Major（重要）：需要修正的重要不符点
- Minor（次要）：可接受的小瑕疵

**ISBP745 引用原则：**
- 明确引用ISBP745相关段落
- 提供具体的审核标准
"""

            # Call LLM
            response = await self.llm.generate(
                prompt=self.prompt_template,
                variables={
                    "lc_requirements": lc_requirements,
                    "actual_documents": actual_documents,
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
                marked_discrepancies = result.get("marked_discrepancies", [])
                total_discrepancies = len(marked_discrepancies)

                # Count severity distribution
                severity_distribution = {"major": 0, "minor": 0}
                for d in marked_discrepancies:
                    severity = d.get("severity", "minor")
                    if severity in severity_distribution:
                        severity_distribution[severity] += 1

                # Determine fallback
                fallback_type = FallbackType.NONE
                if severity_distribution["major"] > 0:
                    fallback_type = FallbackType.SOFT

                # Calculate confidence
                confidence = 95.0
                if total_discrepancies > 0:
                    confidence = max(75, 95 - (total_discrepancies * 3))

                return OperatorOutput(
                    task_id=input_data.task_id,
                    trace_id=input_data.trace_id,
                    result=result,
                    confidence=round(confidence, 2),
                    fallback_type=fallback_type,
                    cited_rules=["UCP600", "ISBP745"],
                    audit_log={
                        "operator": self.name,
                        "version": self.version,
                        "total_discrepancies": total_discrepancies,
                        "severity_distribution": severity_distribution,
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
            logger.error(f"DiscrepancyMarker execution error: {e}")
            raise
