"""FunctionTool wrappers for the automation services."""

import json
import logging
from typing import Optional

from google.adk.tools import FunctionTool
from google.adk.tools.tool_context import ToolContext

from services.gate_learner import GateLearner, GateVerdict
from services.pattern_matcher import PatternMatcher
from services.doc_generator import DocGenerator
from services.sandbox_runner import SandboxRunner

logger = logging.getLogger(__name__)

# Shared service instances
_gate_learner = GateLearner()
_pattern_matcher = PatternMatcher()
_doc_generator = DocGenerator()
_sandbox_runner = SandboxRunner()


async def evaluate_quality_gate(
    gate_name: str,
    score: float,
    tool_context: Optional[ToolContext] = None,
) -> str:
    """Evaluate a quality gate with learning thresholds.

    Args:
        gate_name: Name of the gate (e.g., 'lint', 'unit_tests', 'coverage').
        score: Score between 0.0 and 1.0 representing the gate result.

    Returns:
        JSON string with verdict, confidence, and historical context.
    """
    try:
        result = _gate_learner.evaluate_gate(gate_name, {"score": score})
        # Record this evaluation
        _gate_learner.record_gate_result(
            gate_name,
            passed=result.verdict != GateVerdict.FAIL,
            details=result.message,
        )
        return json.dumps(
            {
                "gate_name": result.gate_name,
                "verdict": result.verdict.value,
                "confidence": result.confidence,
                "message": result.message,
                "historical_pass_rate": result.historical_pass_rate,
                "threshold_used": result.threshold_used,
            },
            indent=2,
        )
    except Exception as e:
        logger.error(f"Error evaluating gate '{gate_name}': {e}")
        return json.dumps({"error": str(e)})


async def get_gate_statistics(
    tool_context: Optional[ToolContext] = None,
) -> str:
    """Get historical pass/fail statistics for all quality gates.

    Returns:
        JSON string with pass rates, run counts, and thresholds per gate.
    """
    try:
        stats = _gate_learner.get_gate_statistics()
        suggestions = _gate_learner.suggest_gate_improvements()
        return json.dumps(
            {"statistics": stats, "suggestions": suggestions},
            indent=2,
        )
    except Exception as e:
        logger.error(f"Error getting gate statistics: {e}")
        return json.dumps({"error": str(e)})


async def match_incident_pattern(
    error_type: str,
    error_message: str,
    tool_name: str = "",
    tool_context: Optional[ToolContext] = None,
) -> str:
    """Find similar past incidents and suggested fixes.

    Args:
        error_type: Type/class of the error (e.g., 'FileNotFoundError').
        error_message: The error message text.
        tool_name: Name of the tool that failed (optional).

    Returns:
        JSON string with matching patterns and suggested actions.
    """
    try:
        matches = _pattern_matcher.match_incident(error_type, error_message, tool_name)
        return json.dumps(
            {
                "matches_found": len(matches),
                "matches": [
                    {
                        "pattern_id": m.pattern_id,
                        "similarity": m.similarity,
                        "occurrences": m.occurrences,
                        "last_seen": m.last_seen,
                        "suggested_actions": m.suggested_actions,
                    }
                    for m in matches[:5]
                ],
            },
            indent=2,
        )
    except Exception as e:
        logger.error(f"Error matching incident pattern: {e}")
        return json.dumps({"error": str(e)})


async def get_failure_trends(
    days: int = 30,
    tool_context: Optional[ToolContext] = None,
) -> str:
    """Get failure trend analysis over recent period.

    Args:
        days: Number of days to analyze (default: 30).

    Returns:
        JSON string with trend direction, top patterns, and daily counts.
    """
    try:
        report = _pattern_matcher.get_failure_trends(days)
        return json.dumps(
            {
                "period_days": report.period_days,
                "total_failures": report.total_failures,
                "trend_direction": report.trend_direction,
                "top_patterns": [
                    {
                        "error_type": p.error_type,
                        "tool_name": p.tool_name,
                        "count": p.count,
                        "frequency_per_week": p.frequency_per_week,
                    }
                    for p in report.top_patterns
                ],
                "daily_counts": report.daily_counts,
            },
            indent=2,
        )
    except Exception as e:
        logger.error(f"Error getting failure trends: {e}")
        return json.dumps({"error": str(e)})


async def generate_file_docs(
    file_path: str,
    tool_context: Optional[ToolContext] = None,
) -> str:
    """Generate contextual documentation for a file based on decision history.

    Args:
        file_path: Path to the file to document.

    Returns:
        Markdown documentation explaining why the code looks the way it does.
    """
    try:
        return _doc_generator.generate_file_context(file_path)
    except Exception as e:
        logger.error(f"Error generating docs for '{file_path}': {e}")
        return f"Error: {e}"


async def run_benchmark(
    command: str,
    iterations: int = 3,
    tool_context: Optional[ToolContext] = None,
) -> str:
    """Run a benchmark command and collect timing statistics.

    Args:
        command: Shell command to execute.
        iterations: Number of times to run (default: 3).

    Returns:
        JSON string with timing statistics and success rate.
    """
    try:
        result = _sandbox_runner.run_benchmark(command, iterations)
        return json.dumps(
            {
                "command": result.command,
                "iterations": result.iterations,
                "times_seconds": result.times_seconds,
                "mean": result.mean,
                "median": result.median,
                "std_dev": result.std_dev,
                "exit_codes": result.exit_codes,
                "success_rate": result.success_rate,
            },
            indent=2,
        )
    except Exception as e:
        logger.error(f"Error running benchmark: {e}")
        return json.dumps({"error": str(e)})


# Export as FunctionTools
evaluate_gate_tool = FunctionTool(func=evaluate_quality_gate)
gate_stats_tool = FunctionTool(func=get_gate_statistics)
match_pattern_tool = FunctionTool(func=match_incident_pattern)
failure_trends_tool = FunctionTool(func=get_failure_trends)
file_docs_tool = FunctionTool(func=generate_file_docs)
benchmark_tool = FunctionTool(func=run_benchmark)
