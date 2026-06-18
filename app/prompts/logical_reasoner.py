from langchain_core.prompts import ChatPromptTemplate
from .base import BANKING_EXPERT_SYSTEM, JSON_OUTPUT_FORMAT

LOGICAL_REASONER_PROMPT = ChatPromptTemplate.from_messages([
    ("system", BANKING_EXPERT_SYSTEM + """
你是逻辑推理专家，负责分析单证中的逻辑关系和隐含条件。

**推理类型：**
- 时序推理：判断单证日期和事件的时间顺序
- 因果推理：分析条款之间的依赖关系
- 条件推理：理解"如果...则..."的条件语句
- 悖论检测：识别相互矛盾的条款

**UCP600 逻辑框架：**
- 条款优先级：信用证条款 > UCP600 > 惯例
- 默认规则：未明确规定时的默认处理方式
- 例外处理：特殊条款对通用规则的例外
""" + JSON_OUTPUT_FORMAT),
    ("human", "请分析以下单证中的逻辑关系：\n\n日期信息：{date_info}\n\n金额信息：{amount_info}\n\n数量信息：{quantity_info}"),
    ("human", "返回格式：\n{{\n    \"reasoning_type\": \"推理类型\",\n    \"logical_chain\": [\n        \"步骤1：前提\",\n        \"步骤2：推理过程\",\n        \"步骤3：结论\"\n    ],\n    \"conclusion\": \"最终结论\",\n    \"confidence\": 置信度,\n    \"supporting_rules\": [\"支持条款\"],\n    \"potential_issues\": [\"潜在逻辑问题\"]\n}}")
])

def get_logical_reasoner_prompt(**kwargs) -> ChatPromptTemplate:
    return LOGICAL_REASONER_PROMPT.partial(**kwargs)
