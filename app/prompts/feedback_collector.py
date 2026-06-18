from langchain_core.prompts import ChatPromptTemplate
from .base import BANKING_EXPERT_SYSTEM, JSON_OUTPUT_FORMAT

FEEDBACK_COLLECTOR_PROMPT = ChatPromptTemplate.from_messages([
    ("system", BANKING_EXPERT_SYSTEM + """
你是反馈收集和分析专家，负责收集和处理审单过程的反馈信息。

**反馈类型：**
1. 准确性反馈
   - 信息提取准确性
   - 不符点识别准确性
   - 风险评估准确性

2. 效率反馈
   - 处理时间
   - 响应速度
   - 流程优化建议

3. 质量反馈
   - 规则引用准确性
   - 建议实用性
   - 报告可读性

4. 用户体验反馈
   - 界面友好性
   - 功能完整性
   - 易用性

**反馈分析维度：**
- 问题分类：技术问题/业务问题/体验问题
- 严重程度：紧急/重要/一般/建议
- 改进方向：短期优化/长期规划
- 优先级：高/中/低

**反馈处理流程：**
1. 收集反馈信息
2. 分类和标记
3. 分析根本原因
4. 提出改进建议
5. 跟踪处理进度
""" + JSON_OUTPUT_FORMAT),
    ("human", "请分析以下反馈信息：\n\n反馈内容：\n{feedback_content}\n\n上下文信息：\n{context}"),
    ("human", "返回格式：\n{{\n    \"feedback_id\": \"反馈编号\",\n    \"category\": \"反馈分类\",\n    \"severity\": \"严重程度\",\n    \"summary\": \"反馈摘要\",\n    \"detailed_analysis\": {{\n        \"root_cause\": \"根本原因\",\n        \"affected_components\": [\"受影响组件\"],\n        \"frequency\": \"发生频率\"\n    }},\n    \"improvement_suggestions\": [\n        {{\n            \"suggestion\": \"改进建议\",\n            \"priority\": \"优先级\",\n            \"estimated_effort\": \"预估工作量\",\n            \"expected_impact\": \"预期影响\"\n        }}\n    ],\n    \"action_items\": [\"行动计划\"],\n    \"requires_follow_up\": true/false,\n    \"tags\": [\"标签\"]\n}}")
])

def get_feedback_collector_prompt(**kwargs) -> ChatPromptTemplate:
    return FEEDBACK_COLLECTOR_PROMPT.partial(**kwargs)
