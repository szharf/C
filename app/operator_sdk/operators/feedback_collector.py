# BankAgent Engine Operator SDK - FeedbackCollector Operator

import json
import uuid
from datetime import datetime
from typing import Dict, Any
import logging

from ..base_operator import BaseOperator, OperatorInput, OperatorOutput, FallbackType
from ..registry import register_operator
from ..schemas import FeedbackCollectorInput, FeedbackCollectorResult
from ...utils.deepseek_client import get_deepseek_client
from ...prompts import get_prompt

logger = logging.getLogger(__name__)


@register_operator
class FeedbackCollector(BaseOperator):
    """
    FeedbackCollector - Human feedback collection operator.

    Collects:
    - Human corrections
    - Negative samples for model training
    - AI vs human comparison
    """
    name = "FeedbackCollector"
    version = "1.0.0"
    description = "Collect human feedback for model training"

    def __init__(self):
        self.llm = get_deepseek_client()
        self.prompt_template = get_prompt(operator_name="FeedbackCollector")

    async def execute(self, input_data: OperatorInput) -> OperatorOutput:
        """Execute feedback collection"""
        try:
            # Get input data - map to expected prompt variables
            ai_prediction = input_data.payload.get("ai_prediction", "")
            human_review = input_data.payload.get("human_review", "")

            # Construct feedback_content from ai_prediction and human_review
            feedback_content = f"AI Prediction:\n{ai_prediction}\n\nHuman Review:\n{human_review}"

            # Get task_id and current_report for context
            task_id = input_data.payload.get("task_id", input_data.task_id)
            current_report = input_data.payload.get("current_report", "")

            # Construct context
            context = json.dumps({
                "task_id": task_id,
                "has_report": bool(current_report),
                "report_length": len(current_report) if current_report else 0,
            }, ensure_ascii=False)

            if not ai_prediction:
                # Use default if no ai_prediction provided
                feedback_content = f"No AI prediction available.\n\nHuman Review:\n{human_review}"

            # Generate negative sample ID
            negative_sample_id = f"NEG-{uuid.uuid4().hex[:12].upper()}"

            # Call LLM for feedback analysis - use correct variable names
            response = await self.llm.generate(
                prompt=self.prompt_template,
                variables={
                    "feedback_content": feedback_content,
                    "context": context,
                },
                response_format={"type": "json_object"},
                operator_name=self.name,
            )

            # Parse result
            try:
                # Check if response is already a dict (from DeepSeekClient) or needs parsing
                if isinstance(response, dict):
                    result = response
                elif isinstance(response, str):
                    result = json.loads(response)
                else:
                    result = {"error": f"Unexpected response type: {type(response)}"}

                # Add sample ID and timestamp to result
                result["negative_sample_id"] = negative_sample_id
                result["timestamp"] = datetime.now().isoformat()

                logger.info(
                    f"FeedbackCollector: Collected feedback sample {negative_sample_id} "
                    f"for task {input_data.task_id}"
                )

                return OperatorOutput(
                    task_id=input_data.task_id,
                    trace_id=input_data.trace_id,
                    result=result,
                    confidence=100.0,
                    fallback_type=FallbackType.NONE,
                    cited_rules=["BAE-Feedback-Loop"],
                    audit_log={
                        "operator": self.name,
                        "version": self.version,
                        "sample_id": negative_sample_id,
                    },
                )

            except json.JSONDecodeError as e:
                return OperatorOutput(
                    task_id=input_data.task_id,
                    trace_id=input_data.trace_id,
                    result={"error": f"Failed to parse LLM response: {e}"},
                    confidence=0.0,
                    fallback_type=FallbackType.SOFT,
                )

        except Exception as e:
            logger.error(f"FeedbackCollector execution error: {e}")
            raise
