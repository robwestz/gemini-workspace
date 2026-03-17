"""Tools for tracking performance metrics."""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

from google.adk.tools import FunctionTool
from google.adk.tools.tool_context import ToolContext  # Alias for google.adk.agents.context.Context

from config import config

logger = logging.getLogger(__name__)


async def record_metric(
    metric_name: str,
    value: float,
    unit: str = "count",
    tags: Optional[str] = None,
    tool_context: Optional[ToolContext] = None,
) -> str:
    """Record a performance metric.

    Args:
        metric_name: Name of the metric (e.g., 'test_pass_rate', 'build_time').
        value: Numeric value of the metric.
        unit: Unit of measurement (count, seconds, percent, bytes).
        tags: Optional comma-separated tags for categorization.

    Returns:
        Confirmation message.
    """
    metrics_dir = config.workspace_root / "memory" / "metrics"
    metrics_dir.mkdir(parents=True, exist_ok=True)

    metrics_file = metrics_dir / "metrics.jsonl"

    entry = {
        "timestamp": datetime.now().isoformat(),
        "name": metric_name,
        "value": value,
        "unit": unit,
        "tags": [t.strip() for t in tags.split(",")] if tags else [],
    }

    try:
        with open(metrics_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
        return f"Metric recorded: {metric_name}={value}{unit}"
    except IOError as e:
        return f"Error recording metric: {e}"


async def get_metric_summary(
    metric_name: str,
    last_n: int = 10,
    tool_context: Optional[ToolContext] = None,
) -> str:
    """Get a summary of recent values for a metric.

    Args:
        metric_name: Name of the metric to summarize.
        last_n: Number of recent entries to analyze.

    Returns:
        Summary statistics for the metric.
    """
    metrics_file = config.workspace_root / "memory" / "metrics" / "metrics.jsonl"

    if not metrics_file.exists():
        return f"No metrics recorded yet for '{metric_name}'."

    try:
        entries = []
        with open(metrics_file, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    entry = json.loads(line.strip())
                    if entry["name"] == metric_name:
                        entries.append(entry)

        if not entries:
            return f"No entries found for metric '{metric_name}'."

        recent = entries[-last_n:]
        values = [e["value"] for e in recent]

        avg = sum(values) / len(values)
        min_val = min(values)
        max_val = max(values)

        return (
            f"Metric: {metric_name} (last {len(recent)} entries)\n"
            f"  Average: {avg:.2f}\n"
            f"  Min: {min_val:.2f}\n"
            f"  Max: {max_val:.2f}\n"
            f"  Latest: {values[-1]:.2f}\n"
            f"  Unit: {recent[-1].get('unit', 'unknown')}"
        )
    except (IOError, json.JSONDecodeError) as e:
        return f"Error reading metrics: {e}"


record_metric_tool = FunctionTool(func=record_metric)
get_metric_summary_tool = FunctionTool(func=get_metric_summary)
