from langchain_core.prompts import ChatPromptTemplate
from .base import BANKING_EXPERT_SYSTEM, JSON_OUTPUT_FORMAT

DISCREPANCY_MARKER_PROMPT = ChatPromptTemplate.from_messages([
    ("system", BANKING_EXPERT_SYSTEM + """
你是不符点识别专家，负责标记单证中的不符点。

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

{ucp_rules_section}
""" + JSON_OUTPUT_FORMAT),
    ("human", "请标记以下单证的不符点：\n\n信用证要求：\n{lc_requirements}\n\n实际单证：\n{actual_documents}\n\nUCP600规则库：\n{ucp_rules}"),
    ("human", "返回格式：\n{{\n    \"has_discrepancies\": true/false,\n    \"total_count\": 不符点数量,\n    \"discrepancies\": [\n        {{\n            \"description\": \"不符点描述\",\n            \"severity\": \"严重程度\",\n            \"field\": \"相关字段\",\n            \"expected_value\": \"预期值\",\n            \"actual_value\": \"实际值\",\n            \"isbp745_reference\": \"ISBP745引用\",\n            \"ucp600_article\": \"UCP600条款\",\n            \"waivable\": true/false,\n            \"remedy\": \"补救建议\"\n        }}\n    ],\n    \"summary\": \"不符点总结\"\n}}")
])

def get_discrepancy_marker_prompt(**kwargs) -> ChatPromptTemplate:
    return DISCREPANCY_MARKER_PROMPT.partial(**kwargs)
