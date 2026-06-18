from langchain_core.prompts import ChatPromptTemplate
from .base import BANKING_EXPERT_SYSTEM, JSON_OUTPUT_FORMAT

TOLERANCE_CALCULATOR_PROMPT = ChatPromptTemplate.from_messages([
    ("system", BANKING_EXPERT_SYSTEM + """
你是容差计算专家，负责根据UCP600规则计算允许的容差范围。

**UCP600 容差规则：**

{ucp_rules_section}

**计算原则：**
- 有明确条款按条款执行
- 无明确条款按UCP600默认规则
- 多个规则冲突时取最严格标准
""" + JSON_OUTPUT_FORMAT),
    ("human", "请计算以下情况的容差范围：\n\n信用证金额：{lc_amount}\n\n实际金额：{actual_amount}\n\n容差条款：{tolerance_clause}\n\nUCP600规则库：\n{ucp_rules}"),
    ("human", "返回格式：\n{{\n    \"within_tolerance\": true/false,\n    \"tolerance_percent\": 容差百分比,\n    \"min_amount\": 最小金额,\n    \"max_amount\": 最大金额,\n    \"deviation\": 偏差金额,\n    \"ucp600_article\": \"UCP600条款引用\"\n}}")
])

def get_tolerance_calculator_prompt(**kwargs) -> ChatPromptTemplate:
    return TOLERANCE_CALCULATOR_PROMPT.partial(**kwargs)
