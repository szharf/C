# BankAgent Engine Operator SDK - ToleranceCalculator Operator

import json
from typing import Dict, Any
import logging

from ..base_operator import BaseOperator, OperatorInput, OperatorOutput, FallbackType
from ..registry import register_operator
from ..schemas import ToleranceCalculatorInput, ToleranceCalculatorResult
from ...utils.deepseek_client import get_deepseek_client
from ...prompts import get_prompt

logger = logging.getLogger(__name__)


@register_operator
class ToleranceCalculator(BaseOperator):
    """
    ToleranceCalculator - UCP600 Article 30 tolerance calculator.

    Calculates:
    - Amount tolerance (About = 10%, default = 5%)
    - Quantity tolerance (About = 10%, packaged goods = no tolerance)
    - Borderline detection
    """
    name = "ToleranceCalculator"
    version = "1.0.0"
    description = "Calculate UCP600 Article 30 tolerances"

    def __init__(self):
        self.llm = get_deepseek_client()
        self.prompt_template = get_prompt(operator_name="ToleranceCalculator")

    async def execute(self, input_data: OperatorInput) -> OperatorOutput:
        """Execute tolerance calculation"""
        try:
            # Get input data
            lc_amount = input_data.payload.get("lc_amount", "")
            actual_amount = input_data.payload.get("actual_amount", "")
            tolerance_clause = input_data.payload.get("tolerance_clause", "")
            ucp_rules = input_data.payload.get("ucp_rules", "")

            if not lc_amount or not actual_amount:
                return OperatorOutput(
                    task_id=input_data.task_id,
                    trace_id=input_data.trace_id,
                    result={"error": "Missing LC amount or actual amount"},
                    confidence=0.0,
                    fallback_type=FallbackType.HARD,
                )

            # 构建 UCP600 规则库 section
            if ucp_rules:
                ucp_rules_section = f"""
**UCP600 容差规则：**

{ucp_rules}
"""
            else:
                # 使用默认的硬编码规则
                ucp_rules_section = """
**UCP600 容差规则：**

**第30条：溢短装**
- 信用证使用"约"、"大约"、"左右"（about, approximately, circa）：
  - 允许数量、金额各有10%的增减幅度
- 即使不允许部分装运：
  - 支取金额不超过信用证金额时
  - 允许数量有5%的伸缩（包装单位件数计数者除外）

**金额容差：**
- 汇票金额：必须与发票金额一致
- 发票金额：不超过信用证金额
- 保险金额：至少为CIF/CIP价格的110%

**数量容差：**
- 散装货物：适用溢短装条款
- 包装货物：以包装单位计数时不适用5%容差

**时间容差：**
- 装运期：必须在规定期间内
- 交单期：不迟于装运日后21天
- 有效期：必须在有效期内交单
"""

            # Call LLM
            response = await self.llm.generate(
                prompt=self.prompt_template,
                variables={
                    "lc_amount": lc_amount,
                    "actual_amount": actual_amount,
                    "tolerance_clause": tolerance_clause,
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
                amount_status = result.get("amount_status", "within")
                quantity_status = result.get("quantity_status", "within")

                # Determine fallback
                fallback_type = FallbackType.NONE
                if "borderline" in [amount_status, quantity_status]:
                    fallback_type = FallbackType.SOFT
                elif "exceed" in [amount_status, quantity_status]:
                    fallback_type = FallbackType.HARD

                # Calculate confidence
                confidence = 100.0
                if amount_status == "borderline" or quantity_status == "borderline":
                    confidence = 88.0
                elif amount_status == "exceed" or quantity_status == "exceed":
                    confidence = 60.0

                return OperatorOutput(
                    task_id=input_data.task_id,
                    trace_id=input_data.trace_id,
                    result=result,
                    confidence=round(confidence, 2),
                    fallback_type=fallback_type,
                    cited_rules=["UCP600 第30条"],
                    audit_log={
                        "operator": self.name,
                        "version": self.version,
                        "amount_status": amount_status,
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
            logger.error(f"ToleranceCalculator execution error: {e}")
            raise
