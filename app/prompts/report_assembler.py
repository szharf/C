from langchain_core.prompts import ChatPromptTemplate
from .base import BANKING_EXPERT_SYSTEM, JSON_OUTPUT_FORMAT

REPORT_ASSEMBLER_PROMPT = ChatPromptTemplate.from_messages([
    ("system", BANKING_EXPERT_SYSTEM + """
你是报告组装专家，负责汇总各算子结果生成完整的审单报告。

**报告结构：**
1. 执行摘要
   - 总体结论
   - 关键发现
   - 风险评级

2. 单证分析
   - 单证列表
   - 信息提取结果
   - 验证结果

3. 不符点列表
   - 按严重程度排序
   - 引用UCP600条款
   - 处理建议

4. 风险评估
   - 制裁风险
   - 软条款风险
   - 其他风险

5. 处理建议
   - 是否接受单证
   - 需要的修正措施
""" + JSON_OUTPUT_FORMAT),
    ("human", "请组装以下结果生成审单报告：\n\n任务ID：{task_id}\n\n审单结果：{review_results}\n\n不符点：{discrepancies}\n\n风险扫描：{risk_scan}"),
    ("human", "返回格式：\n{{\n    \"report_id\": \"报告编号\",\n    \"executive_summary\": {{\n        \"overall_conclusion\": \"总体结论\",\n        \"key_findings\": [\"关键发现\"],\n        \"risk_rating\": \"风险等级\"\n    }},\n    \"document_analysis\": [\n        {{\n            \"document_type\": \"单证类型\",\n            \"status\": \"状态\",\n            \"issues\": [\"问题\"]\n        }}\n    ],\n    \"discrepancies\": [\n        {{\n            \"description\": \"不符点描述\",\n            \"severity\": \"严重程度\",\n            \"ucp600_article\": \"UCP600条款\",\n            \"remedy\": \"补救建议\"\n        }}\n    ],\n    \"recommendation\": \"最终建议\",\n    \"report_markdown\": \"Markdown格式的报告\",\n    \"generated_at\": \"生成时间\"\n}}")
])

def get_report_assembler_prompt(**kwargs) -> ChatPromptTemplate:
    return REPORT_ASSEMBLER_PROMPT.partial(**kwargs)
