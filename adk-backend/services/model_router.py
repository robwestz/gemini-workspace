"""Model routing service that recommends optimal models based on performance data."""

import json
import logging
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

from config import config

logger = logging.getLogger(__name__)


# Relative cost units per model
MODEL_COSTS: dict[str, float] = {
    "gemini-2.5-pro": 7.0,
    "gemini-2.5-flash": 1.0,
    "gemini-2.5-flash-lite": 0.3,
}

# Default routing table: task_type -> model
DEFAULT_ROUTING: dict[str, str] = {
    "planning": "gemini-2.5-pro",
    "coding": "gemini-2.5-flash",
    "classification": "gemini-2.5-flash-lite",
    "analysis": "gemini-2.5-pro",
    "summarization": "gemini-2.5-flash",
    "chat": "gemini-2.5-flash-lite",
}

# Minimum data points before recommending a model swap
MIN_DATA_POINTS = 10


@dataclass
class ModelStats:
    """Aggregated statistics for a model on a specific task type."""

    model: str = ""
    task_type: str = ""
    total_operations: int = 0
    total_duration: float = 0.0
    success_count: int = 0
    failure_count: int = 0
    total_cost_units: float = 0.0

    @property
    def avg_duration(self) -> float:
        if self.total_operations == 0:
            return 0.0
        return self.total_duration / self.total_operations

    @property
    def success_rate(self) -> float:
        if self.total_operations == 0:
            return 0.0
        return self.success_count / self.total_operations

    @property
    def cost_per_op(self) -> float:
        if self.total_operations == 0:
            return 0.0
        return self.total_cost_units / self.total_operations


@dataclass
class CostReport:
    """Cost analysis report across models and task types."""

    total_cost_units: float = 0.0
    cost_by_model: dict[str, float] = field(default_factory=dict)
    cost_by_task_type: dict[str, float] = field(default_factory=dict)
    operations_by_model: dict[str, int] = field(default_factory=dict)
    swap_recommendations: list[str] = field(default_factory=list)
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_dict(self) -> dict:
        return {
            "total_cost_units": round(self.total_cost_units, 2),
            "cost_by_model": {k: round(v, 2) for k, v in self.cost_by_model.items()},
            "cost_by_task_type": {
                k: round(v, 2) for k, v in self.cost_by_task_type.items()
            },
            "operations_by_model": self.operations_by_model,
            "swap_recommendations": self.swap_recommendations,
            "timestamp": self.timestamp,
        }

    def to_summary(self) -> str:
        lines = [
            f"Cost Report ({self.timestamp})",
            f"  Total Cost Units: {self.total_cost_units:.2f}",
            "\nCost by Model:",
        ]
        for model, cost in sorted(
            self.cost_by_model.items(), key=lambda x: x[1], reverse=True
        ):
            ops = self.operations_by_model.get(model, 0)
            lines.append(f"  {model}: {cost:.2f} units ({ops} ops)")

        if self.cost_by_task_type:
            lines.append("\nCost by Task Type:")
            for task, cost in sorted(
                self.cost_by_task_type.items(), key=lambda x: x[1], reverse=True
            ):
                lines.append(f"  {task}: {cost:.2f} units")

        if self.swap_recommendations:
            lines.append("\nSwap Recommendations:")
            for rec in self.swap_recommendations:
                lines.append(f"  - {rec}")

        return "\n".join(lines)


class ModelRouter:
    """Routes tasks to optimal models based on performance history and cost."""

    def __init__(self, performance_path: Optional[Path] = None):
        self._performance_path = performance_path or (
            config.workspace_root / "memory" / "metrics" / "performance.jsonl"
        )
        self._routing_table: dict[str, str] = dict(DEFAULT_ROUTING)

    def _read_performance_data(self) -> list[dict]:
        """Read all performance entries from the JSONL file."""
        if not self._performance_path.exists():
            return []

        entries = []
        try:
            with open(self._performance_path, "r", encoding="utf-8") as f:
                for line in f:
                    stripped = line.strip()
                    if stripped:
                        try:
                            entries.append(json.loads(stripped))
                        except json.JSONDecodeError:
                            continue
        except IOError as e:
            logger.error(f"Could not read performance data: {e}")
        return entries

    def _aggregate_stats(
        self, entries: list[dict]
    ) -> dict[tuple[str, str], ModelStats]:
        """Aggregate performance entries into stats by (task_type, model).

        Performance entries are expected to have:
        - operation: string that may contain the task type
        - duration_seconds: float
        - model: string (optional, defaults to implementation_model)
        - task_type: string (optional)
        - success: bool (optional, defaults to True)
        """
        stats: dict[tuple[str, str], ModelStats] = {}

        for entry in entries:
            task_type = entry.get("task_type", entry.get("operation", "unknown"))
            model = entry.get("model", config.implementation_model)
            duration = entry.get("duration_seconds", 0.0)
            success = entry.get("success", True)

            key = (task_type, model)
            if key not in stats:
                stats[key] = ModelStats(model=model, task_type=task_type)

            s = stats[key]
            s.total_operations += 1
            s.total_duration += duration
            cost_unit = MODEL_COSTS.get(model, 1.0)
            s.total_cost_units += cost_unit

            if success:
                s.success_count += 1
            else:
                s.failure_count += 1

        return stats

    def _find_swap_recommendations(
        self, stats: dict[tuple[str, str], ModelStats]
    ) -> list[str]:
        """Find cases where a cheaper model performs equally well.

        Only recommends swaps when both models have enough data points.
        """
        recommendations = []

        # Group stats by task_type
        by_task: dict[str, list[ModelStats]] = defaultdict(list)
        for (task_type, _model), s in stats.items():
            by_task[task_type].append(s)

        for task_type, model_stats_list in by_task.items():
            if len(model_stats_list) < 2:
                continue

            # Only consider models with enough data
            qualified = [s for s in model_stats_list if s.total_operations >= MIN_DATA_POINTS]
            if len(qualified) < 2:
                continue

            # Sort by cost per op ascending
            qualified.sort(key=lambda s: MODEL_COSTS.get(s.model, 1.0))

            current_model = self._routing_table.get(task_type)
            if not current_model:
                continue

            current_stats = next(
                (s for s in qualified if s.model == current_model), None
            )
            if not current_stats:
                continue

            # Check if a cheaper model has comparable or better success rate
            for candidate in qualified:
                if candidate.model == current_model:
                    continue
                candidate_cost = MODEL_COSTS.get(candidate.model, 1.0)
                current_cost = MODEL_COSTS.get(current_model, 1.0)

                if candidate_cost >= current_cost:
                    continue

                # Comparable means within 5% success rate
                rate_diff = current_stats.success_rate - candidate.success_rate
                if rate_diff <= 0.05:
                    savings = (
                        (current_cost - candidate_cost) / current_cost * 100
                    )
                    recommendations.append(
                        f"For '{task_type}': consider switching from "
                        f"{current_model} to {candidate.model}. "
                        f"Success rates are comparable "
                        f"({current_stats.success_rate:.0%} vs {candidate.success_rate:.0%}), "
                        f"saving ~{savings:.0f}% in cost. "
                        f"Based on {candidate.total_operations} operations."
                    )

        return recommendations

    def route(self, task_type: str) -> str:
        """Get the recommended model for a given task type.

        First checks if performance data suggests a better routing,
        then falls back to the default routing table, then to the
        implementation model from config.

        Args:
            task_type: The type of task (e.g., 'planning', 'coding', 'classification').

        Returns:
            The recommended model name.
        """
        # Check if we have enough data to make a data-driven recommendation
        entries = self._read_performance_data()
        stats = self._aggregate_stats(entries)

        # Find all stats for this task_type with enough data
        candidates = [
            s
            for (tt, _m), s in stats.items()
            if tt == task_type and s.total_operations >= MIN_DATA_POINTS
        ]

        if candidates:
            # Pick the model with the best success_rate / cost ratio
            def efficiency(s: ModelStats) -> float:
                cost = MODEL_COSTS.get(s.model, 1.0)
                return s.success_rate / cost if cost > 0 else 0.0

            best = max(candidates, key=efficiency)
            return best.model

        # Fall back to routing table, then config default
        return self._routing_table.get(task_type, config.implementation_model)

    def get_cost_report(self) -> CostReport:
        """Generate a full cost analysis report."""
        entries = self._read_performance_data()
        stats = self._aggregate_stats(entries)

        report = CostReport()

        for (_task_type, _model), s in stats.items():
            # By model
            report.cost_by_model[s.model] = (
                report.cost_by_model.get(s.model, 0.0) + s.total_cost_units
            )
            report.operations_by_model[s.model] = (
                report.operations_by_model.get(s.model, 0) + s.total_operations
            )

            # By task type
            report.cost_by_task_type[s.task_type] = (
                report.cost_by_task_type.get(s.task_type, 0.0) + s.total_cost_units
            )

            report.total_cost_units += s.total_cost_units

        report.swap_recommendations = self._find_swap_recommendations(stats)

        return report
