from typing import Dict
from langchain_core.prompts import ChatPromptTemplate
import logging

logger = logging.getLogger(__name__)

# 导入所有 Prompt
from .base import BANKING_EXPERT_SYSTEM, UCP600_RULES, JSON_OUTPUT_FORMAT
from .multimodal_parser import MULTIMODAL_PARSER_PROMPT
from .rule_extractor import RULE_EXTRACTOR_PROMPT
from .cross_validator import CROSS_VALIDATOR_PROMPT
from .logical_reasoner import LOGICAL_REASONER_PROMPT
from .risk_scanner import RISK_SCANNER_PROMPT
from .confidence_scorer import CONFIDENCE_SCORER_PROMPT
from .report_assembler import REPORT_ASSEMBLER_PROMPT
from .sanction_guard import SANCTION_GUARD_PROMPT
from .soft_clause_detector import SOFT_CLAUSE_DETECTOR_PROMPT
from .discrepancy_marker import DISCREPANCY_MARKER_PROMPT
from .tolerance_calculator import TOLERANCE_CALCULATOR_PROMPT
from .feedback_collector import FEEDBACK_COLLECTOR_PROMPT

# Prompt 映射表
PROMPT_REGISTRY: Dict[str, ChatPromptTemplate] = {
    "MultiModalParser": MULTIMODAL_PARSER_PROMPT,
    "RuleExtractor": RULE_EXTRACTOR_PROMPT,
    "CrossValidator": CROSS_VALIDATOR_PROMPT,
    "LogicalReasoner": LOGICAL_REASONER_PROMPT,
    "RiskScanner": RISK_SCANNER_PROMPT,
    "ConfidenceScorer": CONFIDENCE_SCORER_PROMPT,
    "ReportAssembler": REPORT_ASSEMBLER_PROMPT,
    "SanctionGuard": SANCTION_GUARD_PROMPT,
    "SoftClauseDetector": SOFT_CLAUSE_DETECTOR_PROMPT,
    "DiscrepancyMarker": DISCREPANCY_MARKER_PROMPT,
    "ToleranceCalculator": TOLERANCE_CALCULATOR_PROMPT,
    "FeedbackCollector": FEEDBACK_COLLECTOR_PROMPT,
}

def get_prompt(operator_name: str, **kwargs) -> ChatPromptTemplate:
    """
    获取指定算子的 Prompt 模板。

    Args:
        operator_name: 算子名称，如 "MultiModalParser"
        **kwargs: 用于部分填充模板的变量

    Returns:
        ChatPromptTemplate: 填充后的 Prompt 模板

    Raises:
        ValueError: 当算子名称不存在时
    """
    if operator_name not in PROMPT_REGISTRY:
        available = ", ".join(PROMPT_REGISTRY.keys())
        raise ValueError(f"未找到算子 '{operator_name}' 的 Prompt。可用算子: {available}")
    template = PROMPT_REGISTRY[operator_name]
    if kwargs:
        template = template.partial(**kwargs)
    logger.debug(f"获取算子 '{operator_name}' 的 Prompt 模板")
    return template

def list_prompts() -> Dict[str, str]:
    """
    列出所有可用的 Prompt 模板。

    Returns:
        Dict[str, str]: 算子名称到模板类型的映射
    """
    return {name: type(tpl).__name__ for name, tpl in PROMPT_REGISTRY.items()}

__all__ = ["get_prompt", "list_prompts", "BANKING_EXPERT_SYSTEM", "UCP600_RULES"]
