from langchain_core.prompts import ChatPromptTemplate
from .base import BANKING_EXPERT_SYSTEM, JSON_OUTPUT_FORMAT

CROSS_VALIDATOR_PROMPT = ChatPromptTemplate.from_messages([
    ("system", BANKING_EXPERT_SYSTEM + """
你是交叉验证专家，负责检查单证与信用证条款之间的一致性。

**验证维度：**
- 单证一致：单证信息与信用证条款必须一致
- 日期逻辑：装运日 < 保险日 < 议付日 < 有效期
- 金额逻辑：发票金额 <= 信用证金额
- 数量逻辑：单证数量应与信用证条款匹配
- 参与方一致：买卖方信息应与信用证一致

{ucp_rules_section}

**相似度计算说明：**
- similarity: 单证与信用证条款的整体相似度百分比（0-100）
- 100% = 完全一致，85-99% = 轻微差异（需人工确认），<85% = 重大不符
""" + JSON_OUTPUT_FORMAT),
    ("human", "请验证以下单证与信用证条款之间的一致性：\n\n单证数据 A：\n{document_a}\n\n单证数据 B：\n{document_b}\n\n信用证规则：\n{lc_terms}"),
    ("human", "返回格式：\n{{\n    \"validation_result\": \"一致/不一致/部分一致\",\n    \"similarity\": 相似度百分比(0-100的数字),\n    \"discrepancies\": [\n        {{\n            \"field\": \"不一致字段\",\n            \"document_value\": \"单证值\",\n            \"lc_value\": \"信用证值\",\n            \"severity\": \"critical/major/minor\"\n        }}\n    ],\n    \"recommendation\": \"建议\"\n}}")
])

def get_cross_validator_prompt(**kwargs) -> ChatPromptTemplate:
    return CROSS_VALIDATOR_PROMPT.partial(**kwargs)
