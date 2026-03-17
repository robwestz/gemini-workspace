"""Trust management service that calculates trust scores and recommends policy changes."""

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Optional

from config import config

logger = logging.getLogger(__name__)


class TrustLevel(str, Enum):
    """Trust levels mapped from numeric trust scores."""

    RESTRICTED = "RESTRICTED"
    SUPERVISED = "SUPERVISED"
    AUTONOMOUS = "AUTONOMOUS"
    FULL_TRUST = "FULL_TRUST"

    @classmethod
    def from_score(cls, score: float) -> "TrustLevel":
        if score < 0.3:
            return cls.RESTRICTED
        elif score < 0.6:
            return cls.SUPERVISED
        elif score < 0.85:
            return cls.AUTONOMOUS
        else:
            return cls.FULL_TRUST


@dataclass
class TrustReport:
    """Full trust status report."""

    trust_score: float = 0.0
    trust_level: TrustLevel = TrustLevel.RESTRICTED
    success_rate: float = 0.0
    total_operations: int = 0
    total_failures: int = 0
    consecutive_successes: int = 0
    days_since_last_failure: Optional[float] = None
    policy_recommendations: list[str] = field(default_factory=list)
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())

    # Score component breakdown
    success_rate_component: float = 0.0
    streak_component: float = 0.0
    recency_component: float = 0.0

    def to_dict(self) -> dict:
        return {
            "trust_score": round(self.trust_score, 3),
            "trust_level": self.trust_level.value,
            "success_rate": round(self.success_rate, 3),
            "total_operations": self.total_operations,
            "total_failures": self.total_failures,
            "consecutive_successes": self.consecutive_successes,
            "days_since_last_failure": (
                round(self.days_since_last_failure, 1)
                if self.days_since_last_failure is not None
                else None
            ),
            "score_breakdown": {
                "success_rate_component": round(self.success_rate_component, 3),
                "streak_component": round(self.streak_component, 3),
                "recency_component": round(self.recency_component, 3),
            },
            "policy_recommendations": self.policy_recommendations,
            "timestamp": self.timestamp,
        }

    def to_summary(self) -> str:
        lines = [
            f"Trust Report ({self.timestamp})",
            f"  Trust Score: {self.trust_score:.3f} [{self.trust_level.value}]",
            f"  Success Rate: {self.success_rate:.1%}",
            f"  Total Operations: {self.total_operations}",
            f"  Total Failures: {self.total_failures}",
            f"  Consecutive Successes: {self.consecutive_successes}",
        ]
        if self.days_since_last_failure is not None:
            lines.append(
                f"  Days Since Last Failure: {self.days_since_last_failure:.1f}"
            )
        else:
            lines.append("  Days Since Last Failure: N/A (no failures recorded)")

        lines.append("\nScore Breakdown:")
        lines.append(f"  Success Rate (x0.4): {self.success_rate_component:.3f}")
        lines.append(f"  Streak Bonus (x0.3): {self.streak_component:.3f}")
        lines.append(f"  Recency Bonus (x0.3): {self.recency_component:.3f}")

        if self.policy_recommendations:
            lines.append("\nPolicy Recommendations:")
            for rec in self.policy_recommendations:
                lines.append(f"  - {rec}")

        return "\n".join(lines)


class TrustManager:
    """Calculates trust scores from operational metrics and recommends policy changes."""

    STREAK_TARGET = 50  # Consecutive successes for max streak bonus
    RECENCY_WINDOW_DAYS = 7  # No failures in this window = full recency bonus

    def __init__(
        self,
        metrics_path: Optional[Path] = None,
        failures_path: Optional[Path] = None,
        policies_dir: Optional[Path] = None,
    ):
        self._metrics_path = metrics_path or (
            config.workspace_root / "memory" / "metrics" / "metrics.jsonl"
        )
        self._failures_path = failures_path or (
            config.workspace_root / "memory" / "metrics" / "failures.jsonl"
        )
        self._policies_dir = policies_dir or (
            config.workspace_root / "context" / "policies"
        )

    def _read_jsonl(self, path: Path) -> list[dict]:
        """Read entries from a JSONL file."""
        if not path.exists():
            return []
        entries = []
        try:
            with open(path, "r", encoding="utf-8") as f:
                for line in f:
                    stripped = line.strip()
                    if stripped:
                        try:
                            entries.append(json.loads(stripped))
                        except json.JSONDecodeError:
                            continue
        except IOError as e:
            logger.error(f"Could not read {path}: {e}")
        return entries

    def _calculate_success_rate(
        self, total_operations: int, total_failures: int
    ) -> float:
        """Calculate the success rate as a fraction of successful operations."""
        if total_operations == 0:
            return 0.0
        successes = total_operations - total_failures
        return max(0.0, successes / total_operations)

    def _calculate_consecutive_successes(
        self, metrics: list[dict], failures: list[dict]
    ) -> int:
        """Calculate consecutive successes from the most recent operation backward.

        Merges metrics and failures by timestamp, then counts backwards from
        the most recent entry to find the first failure.
        """
        if not metrics:
            return 0

        # Build a unified timeline
        events = []
        for m in metrics:
            ts = m.get("timestamp", "")
            events.append({"timestamp": ts, "is_failure": False})
        for f in failures:
            ts = f.get("timestamp", "")
            events.append({"timestamp": ts, "is_failure": True})

        # Sort by timestamp
        events.sort(key=lambda e: e["timestamp"])

        # Count consecutive successes from the end
        streak = 0
        for event in reversed(events):
            if event["is_failure"]:
                break
            streak += 1

        return streak

    def _days_since_last_failure(self, failures: list[dict]) -> Optional[float]:
        """Calculate days since the most recent failure."""
        if not failures:
            return None

        # Find the most recent failure timestamp
        timestamps = []
        for f in failures:
            ts_str = f.get("timestamp", "")
            if ts_str:
                try:
                    ts = datetime.fromisoformat(ts_str)
                    timestamps.append(ts)
                except ValueError:
                    continue

        if not timestamps:
            return None

        latest = max(timestamps)
        delta = datetime.now() - latest
        return delta.total_seconds() / 86400.0

    def _calculate_trust_score(
        self,
        success_rate: float,
        consecutive_successes: int,
        days_since_failure: Optional[float],
    ) -> tuple[float, float, float, float]:
        """Calculate the composite trust score.

        Returns (trust_score, success_component, streak_component, recency_component).
        """
        # Component 1: Success rate (40%)
        success_component = success_rate * 0.4

        # Component 2: Streak bonus (30%)
        streak_bonus = min(consecutive_successes / self.STREAK_TARGET, 1.0)
        streak_component = streak_bonus * 0.3

        # Component 3: Recency bonus (30%)
        if days_since_failure is None:
            # No failures ever recorded -- full bonus
            recency_bonus = 1.0
        elif days_since_failure >= self.RECENCY_WINDOW_DAYS:
            recency_bonus = 1.0
        else:
            # Linear decay: closer to 0 days = lower bonus
            recency_bonus = days_since_failure / self.RECENCY_WINDOW_DAYS
        recency_component = recency_bonus * 0.3

        trust_score = success_component + streak_component + recency_component
        trust_score = max(0.0, min(1.0, trust_score))

        return trust_score, success_component, streak_component, recency_component

    def recommend_policy_changes(
        self, trust_level: TrustLevel
    ) -> list[str]:
        """Recommend policy changes based on the current trust level.

        Reads TOML policy files from the policies directory if they exist,
        and suggests adjustments based on the trust level.
        """
        recommendations = []

        if trust_level == TrustLevel.RESTRICTED:
            recommendations.extend(
                [
                    "Require human approval for all destructive operations (file deletes, git force-push).",
                    "Limit tool execution to read-only operations where possible.",
                    "Enable verbose logging for all tool invocations.",
                    "Reduce max concurrent operations to 1.",
                ]
            )
        elif trust_level == TrustLevel.SUPERVISED:
            recommendations.extend(
                [
                    "Require human approval for destructive operations only.",
                    "Allow read-write operations with automatic rollback enabled.",
                    "Standard logging level is sufficient.",
                    "Allow up to 3 concurrent operations.",
                ]
            )
        elif trust_level == TrustLevel.AUTONOMOUS:
            recommendations.extend(
                [
                    "Human approval only for irreversible operations.",
                    "Full read-write access with periodic audits.",
                    "Reduce logging to warnings and errors only.",
                    "Allow up to 5 concurrent operations.",
                ]
            )
        elif trust_level == TrustLevel.FULL_TRUST:
            recommendations.extend(
                [
                    "Minimal oversight required. Full autonomous operation allowed.",
                    "All operation types permitted without pre-approval.",
                    "Error-only logging is sufficient.",
                    "No concurrency limits needed.",
                ]
            )

        # Check for TOML policy files and add file-specific recommendations
        if self._policies_dir.exists():
            try:
                policy_files = list(self._policies_dir.glob("*.toml"))
                for pf in policy_files:
                    recommendations.append(
                        f"Review policy file '{pf.name}' for alignment with "
                        f"{trust_level.value} trust level."
                    )
            except OSError:
                pass

        return recommendations

    def get_trust_report(self) -> TrustReport:
        """Generate a full trust status report."""
        metrics = self._read_jsonl(self._metrics_path)
        failures = self._read_jsonl(self._failures_path)

        total_operations = len(metrics) + len(failures)
        total_failures = len(failures)

        success_rate = self._calculate_success_rate(total_operations, total_failures)
        consecutive = self._calculate_consecutive_successes(metrics, failures)
        days_since = self._days_since_last_failure(failures)

        trust_score, success_comp, streak_comp, recency_comp = (
            self._calculate_trust_score(success_rate, consecutive, days_since)
        )
        trust_level = TrustLevel.from_score(trust_score)

        policy_recs = self.recommend_policy_changes(trust_level)

        return TrustReport(
            trust_score=trust_score,
            trust_level=trust_level,
            success_rate=success_rate,
            total_operations=total_operations,
            total_failures=total_failures,
            consecutive_successes=consecutive,
            days_since_last_failure=days_since,
            success_rate_component=success_comp,
            streak_component=streak_comp,
            recency_component=recency_comp,
            policy_recommendations=policy_recs,
        )
