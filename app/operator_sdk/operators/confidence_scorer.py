# BankAgent Engine Operator SDK - ConfidenceScorer Operator

import json
from typing import Dict, Any
import logging

from ..base_operator import BaseOperator, OperatorInput, OperatorOutput, FallbackType
from ..registry import register_operator
from ..schemas import ConfidenceScorerInput, ConfidenceScorerResult
from ...utils.deepseek_client import get_deepseek_client
from ...prompts import get_prompt

logger = logging.getLogger(__name__)


@register_operator
class ConfidenceScorer(BaseOperator):
    """
    ConfidenceScorer - Unified confidence scoring operator.

    Calculates unified confidence scores from multiple sources:
    - OCR confidence
    - NLP confidence
    - Rule matching confidence

    Default weights: OCR 40%, NLP 30%, Rule 30%
    """
    name = "ConfidenceScorer"
    version = "1.0.0"
    description = "Calculate unified confidence scores"

    # Default weights
    DEFAULT_WEIGHTS = {
        "ocr": 0.4,
        "nlp": 0.3,
        "rule_match": 0.3,
    }

    def __init__(self):
        self.llm = get_deepseek_client()
        self.prompt_template = get_prompt(operator_name="ConfidenceScorer")

    async def execute(self, input_data: OperatorInput) -> OperatorOutput:
        """Execute confidence scoring"""
        try:
            # Get input data
            ocr_score = input_data.payload.get("ocr_score")
            nlp_score = input_data.payload.get("nlp_score")
            rule_score = input_data.payload.get("rule_score")

            if all(v is None for v in [ocr_score, nlp_score, rule_score]):
                return OperatorOutput(
                    task_id=input_data.task_id,
                    trace_id=input_data.trace_id,
                    result={"error": "No scores provided"},
                    confidence=0.0,
                    fallback_type=FallbackType.HARD,
                )

            # Use BaseOperator's calculate_confidence method
            final_score = self.calculate_confidence(
                ocr_score=ocr_score,
                nlp_score=nlp_score,
                rule_score=rule_score,
            )

            # Determine traffic light
            traffic_light = self.determine_traffic_light_color(final_score)

            # Build weighted breakdown
            weighted_breakdown = {}
            if ocr_score is not None:
                weighted_breakdown["ocr"] = round(ocr_score * self.DEFAULT_WEIGHTS["ocr"], 2)
            if nlp_score is not None:
                weighted_breakdown["nlp"] = round(nlp_score * self.DEFAULT_WEIGHTS["nlp"], 2)
            if rule_score is not None:
                weighted_breakdown["rule_match"] = round(rule_score * self.DEFAULT_WEIGHTS["rule_match"], 2)

            result = {
                "final_score": final_score,
                "weighted_breakdown": weighted_breakdown,
                "traffic_light": traffic_light,
            }

            return OperatorOutput(
                task_id=input_data.task_id,
                trace_id=input_data.trace_id,
                result=result,
                confidence=final_score,
                fallback_type=FallbackType.NONE,
                cited_rules=["BAE-Confidence-Scoring"],
                audit_log={
                    "operator": self.name,
                    "version": self.version,
                    "final_score": final_score,
                    "traffic_light": traffic_light,
                },
            )

        except Exception as e:
            logger.error(f"ConfidenceScorer execution error: {e}")
            raise
