"""GateLearner — learns from historical quality gate results to set dynamic thresholds."""

import json
import logging
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional

from config import config

logger = logging.getLogger(__name__)


class GateVerdict(Enum):
    PASS = "pass"
    FAIL = "fail"
    WARN = "warn"  # passes but below historical average


@dataclass
class GateResult:
    gate_name: str
    verdict: GateVerdict
    confidence: float
    message: str
    historical_pass_rate: float
    threshold_used: float


# Default gate configurations: gate_name -> default threshold (minimum score to pass)
DEFAULT_GATES: dict[str, float] = {
    "lint": 0.9,
    "type_check": 0.95,
    "unit_tests": 0.8,
    "integration_tests": 0.7,
    "coverage": 0.6,
    "review_score": 0.7,
}


class GateLearner:
    """Makes SDLC quality gates learn from historical pass/fail data."""

    def __init__(self, metrics_dir: Optional[Path] = None):
        self._metrics_dir = metrics_dir or (config.workspace_root / "memory" / "metrics")
        self._metrics_file = self._metrics_dir / "metrics.jsonl"
        self._metrics_dir.mkdir(parents=True, exist_ok=True)

    def _load_gate_history(self) -> list[dict]:
        """Load all gate-related entries from the metrics file."""
        entries: list[dict] = []
        if not self._metrics_file.exists():
            return entries
        try:
            with open(self._metrics_file, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        entry = json.loads(line)
                        if entry.get("name", "").startswith("gate."):
                            entries.append(entry)
                    except json.JSONDecodeError:
                        continue
        except IOError as e:
            logger.error(f"Failed to read metrics file: {e}")
        return entries

    def _compute_pass_rate(self, gate_name: str, history: list[dict]) -> tuple[float, int]:
        """Compute historical pass rate for a specific gate.

        Returns:
            Tuple of (pass_rate, total_count).
        """
        relevant = [e for e in history if e.get("name") == f"gate.{gate_name}"]
        if not relevant:
            return 0.0, 0
        passed = sum(1 for e in relevant if e.get("value", 0) >= 1.0)
        total = len(relevant)
        return passed / total, total

    def _compute_dynamic_threshold(
        self, gate_name: str, pass_rate: float, sample_count: int
    ) -> float:
        """Calculate a dynamic threshold based on historical performance.

        With few samples, stays close to the default. As samples grow,
        the threshold moves toward the historical pass rate.
        """
        default = DEFAULT_GATES.get(gate_name, 0.7)

        if sample_count < 5:
            # Not enough data — use default
            return default

        # Blend: weight toward history as sample count grows (cap at 50 samples)
        history_weight = min(sample_count / 50, 0.8)
        # Dynamic threshold sits slightly below the pass rate to allow improvement
        dynamic = pass_rate * 0.95
        return default * (1 - history_weight) + dynamic * history_weight

    def evaluate_gate(self, gate_name: str, metrics: dict) -> GateResult:
        """Evaluate a quality gate using historical data to set dynamic thresholds.

        Args:
            gate_name: Name of the gate (e.g., 'lint', 'unit_tests').
            metrics: Dict with at least a 'score' key (0.0-1.0).

        Returns:
            GateResult with verdict, confidence, and historical context.
        """
        score = metrics.get("score", 0.0)
        history = self._load_gate_history()
        pass_rate, sample_count = self._compute_pass_rate(gate_name, history)
        threshold = self._compute_dynamic_threshold(gate_name, pass_rate, sample_count)

        # Confidence is based on how much data we have
        confidence = min(sample_count / 30, 1.0)

        if score >= threshold:
            if sample_count > 5 and score < pass_rate:
                verdict = GateVerdict.WARN
                message = (
                    f"Gate '{gate_name}' passes (score={score:.2f} >= threshold={threshold:.2f}) "
                    f"but is below historical average ({pass_rate:.2f})."
                )
            else:
                verdict = GateVerdict.PASS
                message = (
                    f"Gate '{gate_name}' passes with score={score:.2f} "
                    f"(threshold={threshold:.2f}, historical pass rate={pass_rate:.2f})."
                )
        else:
            verdict = GateVerdict.FAIL
            message = (
                f"Gate '{gate_name}' fails: score={score:.2f} < threshold={threshold:.2f}. "
                f"Historical pass rate: {pass_rate:.2f} over {sample_count} runs."
            )

        return GateResult(
            gate_name=gate_name,
            verdict=verdict,
            confidence=confidence,
            message=message,
            historical_pass_rate=pass_rate,
            threshold_used=threshold,
        )

    def get_gate_statistics(self) -> dict:
        """Return pass rates and counts for all known gates.

        Returns:
            Dict mapping gate names to their statistics.
        """
        history = self._load_gate_history()
        stats: dict[str, dict] = {}

        all_gate_names = set(DEFAULT_GATES.keys())
        for entry in history:
            name = entry.get("name", "")
            if name.startswith("gate."):
                all_gate_names.add(name[5:])

        for gate_name in sorted(all_gate_names):
            pass_rate, count = self._compute_pass_rate(gate_name, history)
            threshold = self._compute_dynamic_threshold(gate_name, pass_rate, count)
            stats[gate_name] = {
                "pass_rate": round(pass_rate, 3),
                "total_runs": count,
                "current_threshold": round(threshold, 3),
                "default_threshold": DEFAULT_GATES.get(gate_name, 0.7),
            }

        return stats

    def suggest_gate_improvements(self) -> list[str]:
        """Analyze gate history and suggest improvements.

        Returns:
            List of actionable suggestions.
        """
        suggestions: list[str] = []
        history = self._load_gate_history()
        stats = self.get_gate_statistics()

        for gate_name, gate_stats in stats.items():
            pass_rate = gate_stats["pass_rate"]
            count = gate_stats["total_runs"]

            if count == 0:
                suggestions.append(
                    f"Gate '{gate_name}' has no recorded runs. "
                    f"Start recording results to enable learning."
                )
                continue

            if pass_rate < 0.5:
                suggestions.append(
                    f"Gate '{gate_name}' has a low pass rate ({pass_rate:.0%}). "
                    f"Investigate common failure causes and consider adding pre-checks."
                )
            elif pass_rate < 0.75:
                suggestions.append(
                    f"Gate '{gate_name}' pass rate is moderate ({pass_rate:.0%}). "
                    f"Review recent failures for recurring patterns."
                )

            if count < 10:
                suggestions.append(
                    f"Gate '{gate_name}' has only {count} recorded runs. "
                    f"More data is needed for reliable threshold learning."
                )

        # Check for gates that always pass — might be too lenient
        always_pass = [
            name for name, s in stats.items()
            if s["pass_rate"] == 1.0 and s["total_runs"] >= 10
        ]
        if always_pass:
            suggestions.append(
                f"Gates {always_pass} always pass. Consider tightening thresholds "
                f"to maintain quality pressure."
            )

        if not suggestions:
            suggestions.append("All gates are performing well. No improvements suggested.")

        return suggestions

    def record_gate_result(
        self, gate_name: str, passed: bool, details: str = ""
    ) -> None:
        """Record a gate pass/fail result to the metrics file.

        Args:
            gate_name: Name of the gate.
            passed: Whether the gate passed.
            details: Optional details about the result.
        """
        entry = {
            "timestamp": datetime.now().isoformat(),
            "name": f"gate.{gate_name}",
            "value": 1.0 if passed else 0.0,
            "unit": "pass/fail",
            "tags": ["gate", gate_name],
            "details": details,
        }

        try:
            with open(self._metrics_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry) + "\n")
        except IOError as e:
            logger.error(f"Failed to record gate result: {e}")
