"""PatternMatcher — incident response with historical pattern recognition."""

import json
import logging
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from config import config

logger = logging.getLogger(__name__)


@dataclass
class PatternMatch:
    pattern_id: str
    similarity: float  # 0.0-1.0
    occurrences: int
    last_seen: str
    suggested_actions: list[str]
    related_failures: list[dict]


@dataclass
class FailurePattern:
    error_type: str
    tool_name: str
    count: int
    first_seen: str
    last_seen: str
    frequency_per_week: float


@dataclass
class TrendReport:
    period_days: int
    total_failures: int
    trend_direction: str  # "increasing", "decreasing", "stable"
    top_patterns: list[FailurePattern]
    daily_counts: dict[str, int]


def _tokenize(text: str) -> set[str]:
    """Extract lowercase keyword tokens from a string."""
    return set(re.findall(r"[a-z_][a-z0-9_]*", text.lower()))


def _keyword_similarity(tokens_a: set[str], tokens_b: set[str]) -> float:
    """Compute Jaccard similarity between two token sets."""
    if not tokens_a or not tokens_b:
        return 0.0
    intersection = tokens_a & tokens_b
    union = tokens_a | tokens_b
    return len(intersection) / len(union)


class PatternMatcher:
    """Matches incoming incidents against historical failure patterns."""

    def __init__(self, failures_path: Optional[Path] = None):
        self._failures_path = failures_path or (
            config.workspace_root / "memory" / "metrics" / "failures.jsonl"
        )

    def _load_failures(self) -> list[dict]:
        """Load all failure records from the JSONL file."""
        entries: list[dict] = []
        if not self._failures_path.exists():
            return entries
        try:
            with open(self._failures_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        entries.append(json.loads(line))
                    except json.JSONDecodeError:
                        continue
        except IOError as e:
            logger.error(f"Failed to read failures file: {e}")
        return entries

    def _group_into_patterns(
        self, failures: list[dict]
    ) -> dict[str, list[dict]]:
        """Group failures into patterns by error_type + tool_name similarity."""
        patterns: dict[str, list[dict]] = defaultdict(list)
        for failure in failures:
            error_type = failure.get("error_type", "unknown")
            tool_name = failure.get("tool_name", "unknown")
            pattern_id = f"{error_type}::{tool_name}"
            patterns[pattern_id].append(failure)
        return dict(patterns)

    def _suggest_actions(self, pattern_id: str, failures: list[dict]) -> list[str]:
        """Generate suggested fix actions based on the pattern."""
        error_type, tool_name = pattern_id.split("::", 1) if "::" in pattern_id else (pattern_id, "unknown")
        actions: list[str] = []

        count = len(failures)
        if count >= 5:
            actions.append(
                f"Recurring failure ({count} occurrences) in '{tool_name}'. "
                f"Consider adding a guardrail or pre-check."
            )

        if "timeout" in error_type.lower():
            actions.append("Increase timeout or add retry logic.")
        elif "permission" in error_type.lower() or "auth" in error_type.lower():
            actions.append("Check credentials and permission configuration.")
        elif "notfound" in error_type.lower() or "filenotfound" in error_type.lower():
            actions.append("Verify file paths and resource availability before execution.")
        elif "validation" in error_type.lower() or "value" in error_type.lower():
            actions.append("Add input validation before calling the tool.")
        elif "connection" in error_type.lower() or "network" in error_type.lower():
            actions.append("Check network connectivity and add retry with backoff.")
        else:
            actions.append(f"Investigate root cause of {error_type} in {tool_name}.")

        if count >= 3:
            actions.append(
                f"Review the last {min(count, 5)} error messages for common patterns."
            )

        return actions

    def match_incident(
        self, error_type: str, error_message: str, tool_name: str = ""
    ) -> list[PatternMatch]:
        """Find similar past incidents using keyword overlap scoring.

        Args:
            error_type: Type/class of the error.
            error_message: The error message text.
            tool_name: Name of the tool that failed (optional).

        Returns:
            List of PatternMatch objects sorted by relevance (highest first).
        """
        failures = self._load_failures()
        if not failures:
            return []

        patterns = self._group_into_patterns(failures)
        query_tokens = _tokenize(f"{error_type} {error_message} {tool_name}")

        matches: list[PatternMatch] = []
        for pattern_id, pattern_failures in patterns.items():
            # Build token set from all failures in this pattern
            pattern_text_parts: list[str] = []
            for f in pattern_failures:
                pattern_text_parts.append(f.get("error_type", ""))
                pattern_text_parts.append(f.get("error_message", ""))
                pattern_text_parts.append(f.get("tool_name", ""))
            pattern_tokens = _tokenize(" ".join(pattern_text_parts))

            similarity = _keyword_similarity(query_tokens, pattern_tokens)
            if similarity < 0.05:
                continue

            # Boost similarity if error_type or tool_name matches exactly
            p_error_type, p_tool_name = (
                pattern_id.split("::", 1) if "::" in pattern_id else (pattern_id, "")
            )
            if error_type.lower() == p_error_type.lower():
                similarity = min(similarity + 0.3, 1.0)
            if tool_name and tool_name.lower() == p_tool_name.lower():
                similarity = min(similarity + 0.2, 1.0)

            timestamps = [
                f.get("timestamp", "") for f in pattern_failures if f.get("timestamp")
            ]
            last_seen = max(timestamps) if timestamps else "unknown"

            matches.append(
                PatternMatch(
                    pattern_id=pattern_id,
                    similarity=round(similarity, 3),
                    occurrences=len(pattern_failures),
                    last_seen=last_seen,
                    suggested_actions=self._suggest_actions(pattern_id, pattern_failures),
                    related_failures=pattern_failures[-5:],  # last 5
                )
            )

        matches.sort(key=lambda m: m.similarity, reverse=True)
        return matches

    def get_failure_trends(self, days: int = 30) -> TrendReport:
        """Show failure frequency over a time period.

        Args:
            days: Number of days to analyze.

        Returns:
            TrendReport with trend direction, top patterns, and daily counts.
        """
        failures = self._load_failures()
        cutoff = datetime.now() - timedelta(days=days)

        recent: list[dict] = []
        for f in failures:
            ts_str = f.get("timestamp", "")
            try:
                ts = datetime.fromisoformat(ts_str)
                if ts >= cutoff:
                    recent.append(f)
            except (ValueError, TypeError):
                continue

        # Daily counts
        daily_counts: dict[str, int] = defaultdict(int)
        for f in recent:
            try:
                day = datetime.fromisoformat(f["timestamp"]).strftime("%Y-%m-%d")
                daily_counts[day] += 1
            except (ValueError, KeyError):
                continue

        # Determine trend direction by comparing first half vs second half
        if len(daily_counts) >= 4:
            sorted_days = sorted(daily_counts.keys())
            mid = len(sorted_days) // 2
            first_half_avg = sum(daily_counts[d] for d in sorted_days[:mid]) / max(mid, 1)
            second_half_avg = sum(daily_counts[d] for d in sorted_days[mid:]) / max(
                len(sorted_days) - mid, 1
            )
            if second_half_avg > first_half_avg * 1.2:
                trend = "increasing"
            elif second_half_avg < first_half_avg * 0.8:
                trend = "decreasing"
            else:
                trend = "stable"
        else:
            trend = "stable"

        # Top patterns
        top_patterns = self.get_top_failure_patterns(n=5)

        return TrendReport(
            period_days=days,
            total_failures=len(recent),
            trend_direction=trend,
            top_patterns=top_patterns,
            daily_counts=dict(daily_counts),
        )

    def get_top_failure_patterns(self, n: int = 10) -> list[FailurePattern]:
        """Get the most frequent failure patterns.

        Args:
            n: Number of top patterns to return.

        Returns:
            List of FailurePattern objects sorted by count (descending).
        """
        failures = self._load_failures()
        patterns = self._group_into_patterns(failures)

        result: list[FailurePattern] = []
        for pattern_id, pattern_failures in patterns.items():
            error_type, tool_name = (
                pattern_id.split("::", 1) if "::" in pattern_id else (pattern_id, "unknown")
            )

            timestamps = []
            for f in pattern_failures:
                try:
                    timestamps.append(datetime.fromisoformat(f.get("timestamp", "")))
                except (ValueError, TypeError):
                    continue

            if timestamps:
                first_seen = min(timestamps).isoformat()
                last_seen = max(timestamps).isoformat()
                span_weeks = max(
                    (max(timestamps) - min(timestamps)).total_seconds() / (7 * 86400),
                    1.0,
                )
                freq = len(pattern_failures) / span_weeks
            else:
                first_seen = "unknown"
                last_seen = "unknown"
                freq = 0.0

            result.append(
                FailurePattern(
                    error_type=error_type,
                    tool_name=tool_name,
                    count=len(pattern_failures),
                    first_seen=first_seen,
                    last_seen=last_seen,
                    frequency_per_week=round(freq, 2),
                )
            )

        result.sort(key=lambda p: p.count, reverse=True)
        return result[:n]
