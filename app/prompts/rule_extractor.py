from langchain_core.prompts import ChatPromptTemplate
from .base import BANKING_EXPERT_SYSTEM, JSON_OUTPUT_FORMAT

RULE_EXTRACTOR_PROMPT = ChatPromptTemplate.from_messages([
    ("system", BANKING_EXPERT_SYSTEM + """
你是规则提取专家，负责从信用证条款中提取关键规则和要求。

**规则类型识别：**
- 单证要求：发票、提单、保险单等
- 时间限制：装运期、有效期、交单期
- 金额限制：信用证金额、溢短装条款
- 贸易术语：FOB、CIF、EXW 等
- 特殊条款：软条款、制裁条款、第三方条款

**UCP600 条款映射：**
- 识别条款对应的 UCP600 具体条文
- 标注条款的强制性（必须/应该/可以）
""" + JSON_OUTPUT_FORMAT),
    ("human", "请从以下信用证条款中提取规则：\n\n{lc_text}"),
    ("human", "返回格式：\n{{\n    \"rules\": [\n        {{\n            \"rule_type\": \"规则类型\",\n            \"description\": \"规则描述\",\n            \"ucp600_article\": \"对应UCP600条款\",\n            \"mandatory\": true/false,\n            \"entities\": [\"相关实体\"]\n        }}\n    ],\n    \"document_requirements\": [\"所需单证列表\"],\n    \"time_constraints\": {{...}},\n    \"amount_constraints\": {{...}}\n}}")
])

def get_rule_extractor_prompt(**kwargs) -> ChatPromptTemplate:
    return RULE_EXTRACTOR_PROMPT.partial(**kwargs)
