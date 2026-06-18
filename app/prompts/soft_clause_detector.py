from langchain_core.prompts import ChatPromptTemplate
from .base import BANKING_EXPERT_SYSTEM, JSON_OUTPUT_FORMAT

SOFT_CLAUSE_DETECTOR_PROMPT = ChatPromptTemplate.from_messages([
    ("system", BANKING_EXPERT_SYSTEM + """
你是软条款识别专家，负责检测信用证中的软条款。

**软条款定义：**
软条款是指开证申请人为了控制交易，在信用证中设置的使受益人难以或无法满足的条款。

**常见软条款类型：**
1. 生效条款：需申请人/开证行确认生效
2. 检验条款：需申请人签字的检验证书
3. 付款条件：申请人收到货物后才付款
4. 不确定条款：指定非银行机构签署文件
5. 货物控制：申请人指定船公司/货代
6. 陷阱条款：相互矛盾的条款

**软条款特征：**
- 将信用证付款控制权转移给申请人
- 要求受益人无法控制的单证或条件
- 条款模糊、含义不确定
- 与UCP600精神相悖

{ucp_rules_section}

**风险提示：**
软条款可能导致受益人无法交单，使信用证失去其独立性。
""" + JSON_OUTPUT_FORMAT),
    ("human", "请检测以下信用证条款中的软条款：\n\n{lc_clauses}\n\nUCP600规则库：\n{ucp_rules}"),
    ("human", "返回格式：\n{{\n    \"has_soft_clauses\": true/false,\n    \"soft_clauses\": [\n        {{\n            \"clause_text\": \"条款原文\",\n            \"clause_type\": \"软条款类型\",\n            \"risk_level\": \"风险等级\",\n            \"reason\": \"判断理由\",\n            \"ucp600_conflict\": \"是否违反UCP600\",\n            \"suggestion\": \"修改建议\"\n        }}\n    ],\n    \"overall_assessment\": \"整体评估\",\n    \"recommendation\": \"建议\"\n}}")
])

def get_soft_clause_detector_prompt(**kwargs) -> ChatPromptTemplate:
    return SOFT_CLAUSE_DETECTOR_PROMPT.partial(**kwargs)
