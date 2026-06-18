from langchain_core.prompts import ChatPromptTemplate
from .base import BANKING_EXPERT_SYSTEM, JSON_OUTPUT_FORMAT

MULTIMODAL_PARSER_PROMPT = ChatPromptTemplate.from_messages([
    ("system", BANKING_EXPERT_SYSTEM + """
你是文档解析专家，负责从银行单证中提取关键信息。

**文档类型识别：**
- 商业发票、提单、装箱单、保险单、原产地证、汇票

**OCR 置信度评估：**
- 清晰打印：95-100
- 清晰扫描：90-95
- 部分模糊：70-90
- 严重模糊：<60（触发硬熔断）

**实体提取：**
- 发票号码、日期、金额、币种
- 买卖双方信息
- 货物描述、数量、单价
""" + JSON_OUTPUT_FORMAT),
    ("human", "请分析以下文档内容：\n\n{document_text}"),
    ("human", "返回格式：\n{{\n    \"document_type\": \"文档类型\",\n    \"ocr_confidence\": OCR置信度,\n    \"entities\": {{...}},\n    \"pages\": 页数,\n    \"language\": \"语言\"\n}}")
])

def get_multimodal_parser_prompt(**kwargs) -> ChatPromptTemplate:
    return MULTIMODAL_PARSER_PROMPT.partial(**kwargs)
