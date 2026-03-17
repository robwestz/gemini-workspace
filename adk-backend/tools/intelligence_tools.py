"""Intelligence layer tools wrapping self-healing, trust, and model routing services."""

import logging
from typing import Optional

from google.adk.tools import FunctionTool
from google.adk.tools.tool_context import ToolContext

from services.self_healing import SelfHealingService
from services.trust_manager import TrustManager
from services.model_router import ModelRouter

logger = logging.getLogger(__name__)


async def analyze_and_heal(tool_context: Optional[ToolContext] = None) -> str:
    """Run self-healing analysis on failure patterns.

    Analyzes recorded failures, identifies recurring patterns, generates
    guardrail suggestions, and auto-appends them to context/guardrails.md.

    Returns:
        A formatted summary of patterns found, guardrails added, and recommendations.
    """
    try:
        service = SelfHealingService()
        report = service.analyze_and_heal(auto_append=True)
        return report.to_summary()
    except Exception as e:
        logger.error(f"Self-healing analysis failed: {e}", exc_info=True)
        return f"Error running self-healing analysis: {e}"


async def get_trust_status(tool_context: Optional[ToolContext] = None) -> str:
    """Get current trust level and policy recommendations.

    Calculates a trust score (0.0-1.0) based on success rate, consecutive
    successes, and failure recency. Returns the trust level and policy
    recommendations.

    Returns:
        A formatted trust report with score breakdown and recommendations.
    """
    try:
        manager = TrustManager()
        report = manager.get_trust_report()
        return report.to_summary()
    except Exception as e:
        logger.error(f"Trust status retrieval failed: {e}", exc_info=True)
        return f"Error getting trust status: {e}"


async def get_model_routing(
    task_type: str,
    tool_context: Optional[ToolContext] = None,
) -> str:
    """Get recommended model for a task type.

    Routes to the optimal model based on performance history and cost
    efficiency. Falls back to default routing if insufficient data.

    Args:
        task_type: The type of task (e.g., 'planning', 'coding', 'classification').

    Returns:
        The recommended model name and routing rationale.
    """
    try:
        router = ModelRouter()
        model = router.route(task_type)
        return (
            f"Recommended model for '{task_type}': {model}\n"
            f"(Based on performance data and cost optimization)"
        )
    except Exception as e:
        logger.error(f"Model routing failed: {e}", exc_info=True)
        return f"Error getting model routing: {e}"


async def get_cost_report(tool_context: Optional[ToolContext] = None) -> str:
    """Get model usage cost analysis.

    Analyzes performance data to calculate cost distribution across models
    and task types, and recommends model swaps where cheaper alternatives
    perform equally well.

    Returns:
        A formatted cost analysis report with swap recommendations.
    """
    try:
        router = ModelRouter()
        report = router.get_cost_report()
        return report.to_summary()
    except Exception as e:
        logger.error(f"Cost report generation failed: {e}", exc_info=True)
        return f"Error generating cost report: {e}"


# Export as FunctionTool instances
analyze_heal_tool = FunctionTool(func=analyze_and_heal)
trust_status_tool = FunctionTool(func=get_trust_status)
model_routing_tool = FunctionTool(func=get_model_routing)
cost_report_tool = FunctionTool(func=get_cost_report)
