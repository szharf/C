# BankAgent Engine Operator SDK - Base Operator

from pydantic import BaseModel, Field, field_validator
from typing import Dict, Any, List, Optional
from abc import ABC, abstractmethod
from enum import Enum
import uuid
import asyncio
from datetime import datetime

from ..config import settings


class FallbackType(str, Enum):
    """Fallback type enum"""
    NONE = "none"
    SOFT = "soft"
    HARD = "hard"


class OperatorError(Exception):
    """Operator execution error"""

    def __init__(self, message: str, operator_name: str, fallback_type: FallbackType = FallbackType.SOFT):
        self.message = message
        self.operator_name = operator_name
        self.fallback_type = fallback_type
        super().__init__(message)


class OperatorInput(BaseModel):
    """Standard input for all operators"""
    task_id: str = Field(..., description="Task identifier")
    trace_id: str = Field(default_factory=lambda: str(uuid.uuid4()), description="Trace ID for tracking")
    payload: Dict[str, Any] = Field(default_factory=dict, description="Operator-specific input data")
    context: Dict[str, Any] = Field(default_factory=dict, description="Shared context (knowledge base, lists, etc.)")

    @field_validator("task_id")
    @classmethod
    def validate_task_id(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("task_id cannot be empty")
        return v


class OperatorOutput(BaseModel):
    """Standard output for all operators"""
    task_id: str
    trace_id: str
    result: Dict[str, Any] = Field(default_factory=dict, description="Operator execution result")
    confidence: float = Field(default=100.0, ge=0.0, le=100.0, description="Confidence score (0-100)")
    fallback_type: FallbackType = Field(default=FallbackType.NONE, description="Fallback trigger type")
    cited_rules: List[str] = Field(default_factory=list, description="Cited rules (UCP600, ISBP745, etc.)")
    audit_log: Dict[str, Any] = Field(default_factory=dict, description="Audit log entry")
    execution_time_ms: float = Field(default=0.0, description="Execution time in milliseconds")

    @field_validator("confidence")
    @classmethod
    def validate_confidence(cls, v: float) -> float:
        return round(v, 2)


class BaseOperator(ABC):
    """
    Base class for all operators in the BankAgent Engine.

    All operators must inherit from this class and implement the execute method.
    """

    # Operator metadata (must be overridden by subclasses)
    name: str = "BaseOperator"
    version: str = "1.0.0"
    description: str = "Base operator class"

    # Configuration
    timeout: int = 300  # seconds
    retry_count: int = 0
    retry_delay: float = 1.0  # seconds

    @abstractmethod
    async def execute(self, input_data: OperatorInput) -> OperatorOutput:
        """
        Execute the operator logic.

        Args:
            input_data: Standardized operator input

        Returns:
            OperatorOutput: Standardized operator output

        Raises:
            OperatorError: If execution fails
        """
        pass

    async def fallback_hook(self, output: OperatorOutput) -> None:
        """
        Platform-level fallback hook (called automatically after execute).

        This method is called by the platform to trigger the appropriate
        fallback action based on the output's fallback_type.
        """
        from .guardrail import GuardrailEngine

        if output.fallback_type == FallbackType.HARD:
            await GuardrailEngine.hard_block(output)
        elif output.fallback_type == FallbackType.SOFT:
            await GuardrailEngine.soft_review(output)

    def calculate_confidence(
        self,
        ocr_score: Optional[float] = None,
        nlp_score: Optional[float] = None,
        rule_score: Optional[float] = None,
        weights: Optional[Dict[str, float]] = None,
    ) -> float:
        """
        Calculate unified confidence score.

        Default weights: OCR 40%, NLP 30%, Rule Match 30%

        Args:
            ocr_score: OCR confidence score (0-100)
            nlp_score: NLP confidence score (0-100)
            rule_score: Rule matching score (0-100)
            weights: Custom weights for each component

        Returns:
            Final confidence score (0-100)
        """
        default_weights = {"ocr": 0.4, "nlp": 0.3, "rule": 0.3}
        if weights:
            default_weights.update(weights)

        scores = []
        total_weight = 0.0

        if ocr_score is not None:
            scores.append(ocr_score * default_weights["ocr"])
            total_weight += default_weights["ocr"]

        if nlp_score is not None:
            scores.append(nlp_score * default_weights["nlp"])
            total_weight += default_weights["nlp"]

        if rule_score is not None:
            scores.append(rule_score * default_weights["rule"])
            total_weight += default_weights["rule"]

        if total_weight > 0:
            return round(sum(scores) / total_weight, 2)
        return 100.0

    def should_trigger_hard_fallback(
        self,
        ocr_confidence: Optional[float] = None,
        sanction_match: Optional[float] = None,
        soft_clause_fatal: bool = False,
    ) -> bool:
        """
        Determine if hard fallback should be triggered.

        Hard fallback conditions (based on test_mode setting):
        1. OCR confidence < threshold (30% in test mode, 60% in strict mode)
        2. Sanction match >= threshold (99% in test mode, 95% in strict mode)
        3. Fatal soft clause detected

        Args:
            ocr_confidence: OCR confidence score
            sanction_match: Sanction list match score
            soft_clause_fatal: Whether fatal soft clause detected

        Returns:
            True if hard fallback should be triggered
        """
        # Get thresholds based on test_mode
        ocr_threshold = settings.ocr_confidence_threshold_hard[0] if settings.test_mode else settings.ocr_confidence_threshold_hard[1]
        sanction_threshold = settings.sanction_match_threshold_hard[0] if settings.test_mode else settings.sanction_match_threshold_hard[1]

        if ocr_confidence is not None and ocr_confidence < ocr_threshold:
            return True
        if sanction_match is not None and sanction_match >= sanction_threshold:
            return True
        if soft_clause_fatal:
            return True
        return False

    def should_trigger_soft_fallback(
        self,
        similarity: Optional[float] = None,
        confidence: Optional[float] = None,
    ) -> bool:
        """
        Determine if soft fallback should be triggered.

        Soft fallback conditions (based on test_mode setting):
        1. Similarity in range [low, high) (70-99% in test mode, 85-99% in strict mode)
        2. Confidence in range [low, high) (40-99% in test mode, 60-95% in strict mode)

        Args:
            similarity: Text similarity score
            confidence: Overall confidence score

        Returns:
            True if soft fallback should be triggered
        """
        # Get thresholds based on test_mode
        similarity_low = settings.similarity_threshold_soft_low[0] if settings.test_mode else settings.similarity_threshold_soft_low[1]
        similarity_high = settings.similarity_threshold_soft_high[0] if settings.test_mode else settings.similarity_threshold_soft_high[1]
        confidence_low = settings.confidence_threshold_soft_low[0] if settings.test_mode else settings.confidence_threshold_soft_low[1]
        confidence_high = settings.confidence_threshold_soft_high[0] if settings.test_mode else settings.confidence_threshold_soft_high[1]

        if similarity is not None and similarity_low <= similarity < similarity_high:
            return True
        if confidence is not None and confidence_low <= confidence < confidence_high:
            return True
        return False

    def determine_traffic_light_color(self, confidence: float) -> str:
        """
        Determine traffic light color based on confidence.

        Args:
            confidence: Confidence score (0-100)

        Returns:
            "green", "yellow", or "red"
        """
        # Get thresholds based on test_mode
        green_threshold = settings.confidence_threshold_soft_high[0] if settings.test_mode else settings.confidence_threshold_soft_high[1]
        yellow_threshold = settings.confidence_threshold_soft_low[0] if settings.test_mode else settings.confidence_threshold_soft_low[1]

        if confidence >= green_threshold:
            return "green"
        elif confidence >= yellow_threshold:
            return "yellow"
        else:
            return "red"

    async def execute_with_retry(
        self,
        input_data: OperatorInput,
    ) -> OperatorOutput:
        """
        Execute operator with retry logic.

        Args:
            input_data: Operator input

        Returns:
            OperatorOutput

        Raises:
            OperatorError: If all retries fail
        """
        last_error = None

        for attempt in range(self.retry_count + 1):
            try:
                start_time = asyncio.get_event_loop().time()
                output = await asyncio.wait_for(
                    self.execute(input_data),
                    timeout=self.timeout,
                )
                execution_time = (asyncio.get_event_loop().time() - start_time) * 1000
                output.execution_time_ms = round(execution_time, 2)
                return output
            except asyncio.TimeoutError:
                last_error = OperatorError(
                    f"Operator {self.name} timed out after {self.timeout}s",
                    self.name,
                    FallbackType.HARD,
                )
            except OperatorError as e:
                last_error = e
            except Exception as e:
                last_error = OperatorError(
                    f"Operator {self.name} failed: {str(e)}",
                    self.name,
                    FallbackType.SOFT,
                )

            if attempt < self.retry_count:
                await asyncio.sleep(self.retry_delay * (2**attempt))  # Exponential backoff

        raise last_error  # type: ignore
