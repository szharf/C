# BankAgent Engine Operator SDK - Guardrail Engine

from typing import Dict, Any, Optional, Callable
from enum import Enum
import asyncio
from datetime import datetime
import logging

from .base_operator import OperatorOutput, FallbackType

logger = logging.getLogger(__name__)


class TrafficLightColor(str, Enum):
    """Traffic light color enum"""
    GREEN = "green"
    YELLOW = "yellow"
    RED = "red"


class GuardrailEngine:
    """
    Platform-level guardrail engine for managing fallbacks and traffic lights.

    This engine is responsible for:
    1. Hard fallback (hard block) - immediate termination
    2. Soft fallback (soft review) - requires human confirmation
    3. Traffic light system - visual confidence indication
    4. Alert routing - push to appropriate queues
    """

    # Alert handlers (can be registered)
    _hard_block_handlers: list[Callable] = []
    _soft_review_handlers: list[Callable] = []

    @classmethod
    def register_hard_block_handler(cls, handler: Callable) -> None:
        """Register a handler for hard block events"""
        cls._hard_block_handlers.append(handler)

    @classmethod
    def register_soft_review_handler(cls, handler: Callable) -> None:
        """Register a handler for soft review events"""
        cls._soft_review_handlers.append(handler)

    @classmethod
    async def hard_block(cls, output: OperatorOutput) -> None:
        """
        Handle hard fallback (hard block).

        Actions:
        1. Freeze the workflow immediately
        2. Send Sev-1 alert to compliance queue
        3. Lock the task card
        4. Only show "Transfer to Compliance" or "Reject" buttons

        Args:
            output: Operator output that triggered hard block
        """
        logger.error(
            f"🔴 HARD BLOCK triggered for task {output.task_id}. "
            f"Operator audit log: {output.audit_log}"
        )

        # Call registered handlers
        for handler in cls._hard_block_handlers:
            try:
                if asyncio.iscoroutinefunction(handler):
                    await handler(output)
                else:
                    handler(output)
            except Exception as e:
                logger.error(f"Error in hard block handler: {e}")

        # In production, this would call the compliance alert API
        # await alert_service.send_sev1_alert(
        #     task_id=output.task_id,
        #     reason="Hard fallback triggered",
        #     details=output.audit_log,
        # )

    @classmethod
    async def soft_review(cls, output: OperatorOutput) -> None:
        """
        Handle soft fallback (soft review).

        Actions:
        1. Mark task as "requires human confirmation"
        2. Yellow highlight on the task card
        3. Show "Confirm" / "Modify" / "Reject" buttons
        4. Require human reviewer to acknowledge

        Args:
            output: Operator output that triggered soft review
        """
        logger.warning(
            f"🟡 SOFT REVIEW triggered for task {output.task_id}. "
            f"Confidence: {output.confidence}%. "
            f"Cited rules: {output.cited_rules}"
        )

        # Call registered handlers
        for handler in cls._soft_review_handlers:
            try:
                if asyncio.iscoroutinefunction(handler):
                    await handler(output)
                else:
                    handler(output)
            except Exception as e:
                logger.error(f"Error in soft review handler: {e}")

        # In production, this would update the task status
        # await task_service.update_status(
        #     task_id=output.task_id,
        #     status="requires_review",
        # )

    @classmethod
    def determine_traffic_light(cls, confidence: float) -> TrafficLightColor:
        """
        Determine traffic light color based on confidence.

        Rules:
        - Green (>95%): Auto-collapse, pass review
        - Yellow (60%-95%): Default expand, require confirmation
        - Red (<60% or hard block): Lock task, transfer to compliance

        Args:
            confidence: Confidence score (0-100)

        Returns:
            TrafficLightColor
        """
        if confidence > 95:
            return TrafficLightColor.GREEN
        elif confidence >= 60:
            return TrafficLightColor.YELLOW
        else:
            return TrafficLightColor.RED

    @classmethod
    def get_traffic_light_display(cls, color: TrafficLightColor) -> Dict[str, Any]:
        """
        Get display configuration for traffic light color.

        Args:
            color: Traffic light color

        Returns:
            Display configuration dict
        """
        displays = {
            TrafficLightColor.GREEN: {
                "emoji": "🟢",
                "label": "Pass",
                "action": "auto_collapse",
                "css_class": "traffic-light-green",
            },
            TrafficLightColor.YELLOW: {
                "emoji": "🟡",
                "label": "Review Required",
                "action": "require_confirmation",
                "css_class": "traffic-light-yellow",
            },
            TrafficLightColor.RED: {
                "emoji": "🔴",
                "label": "Blocked",
                "action": "lock_task",
                "css_class": "traffic-light-red",
            },
        }
        return displays.get(color, displays[TrafficLightColor.GREEN])

    @classmethod
    async def evaluate_and_route(
        cls,
        output: OperatorOutput,
    ) -> Dict[str, Any]:
        """
        Evaluate output and determine routing action.

        Args:
            output: Operator output to evaluate

        Returns:
            Routing decision dict
        """
        color = cls.determine_traffic_light(output.confidence)
        display = cls.get_traffic_light_display(color)

        routing_decision = {
            "task_id": output.task_id,
            "trace_id": output.trace_id,
            "confidence": output.confidence,
            "traffic_light": color.value,
            "fallback_type": output.fallback_type.value,
            "action": display["action"],
            "display": display,
            "cited_rules": output.cited_rules,
            "timestamp": datetime.now().isoformat(),
        }

        # Trigger appropriate fallback action
        if output.fallback_type == FallbackType.HARD:
            await cls.hard_block(output)
        elif output.fallback_type == FallbackType.SOFT:
            await cls.soft_review(output)

        return routing_decision


# Default handlers for development
async def _default_hard_block_handler(output: OperatorOutput) -> None:
    """Default hard block handler for development"""
    print(f"🔴 HARD BLOCK: Task {output.task_id} transferred to compliance queue")


async def _default_soft_review_handler(output: OperatorOutput) -> None:
    """Default soft review handler for development"""
    print(f"🟡 SOFT REVIEW: Task {output.task_id} requires human confirmation")


# Register default handlers
GuardrailEngine.register_hard_block_handler(_default_hard_block_handler)
GuardrailEngine.register_soft_review_handler(_default_soft_review_handler)
