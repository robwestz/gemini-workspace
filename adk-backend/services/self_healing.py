"""Self-healing service that analyzes failure patterns and generates guardrails."""

import json
import logging
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

from config import config

logger = logging.getLogger(__name__)


@dataclass
class HealingReport:
    """Structured report from a self-healing analysis run."""

    patterns_found: list[dict] = field(default_factory=list)
    guardrails_added: list[str] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)
    total_failures_analyzed: int = 0
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_dict(self) -> dict:
        return {
            "patterns_found": self.patterns_found,
            "guardrails_added": self.guardrails_added,
            "recommendations": self.recommendations,
            "total_failures_analyzed": self.total_failures_analyzed,
            "timestamp": self.timestamp,
        }

    def to_summary(self) -> str:
        lines = [
            f"Self-Healing Report ({self.timestamp})",
            f"  Failures analyzed: {self.total_failures_analyzed}",
            f"  Patterns found: {len(self.patterns_found)}",
            f"  Guardrails added: {len(self.guardrails_added)}",
            f"  Recommendations: {len(self.recommendations)}",
        ]
        if self.patterns_found:
            lines.append("\nRecurring Patterns:")
            for p in self.patterns_found:
                lines.append(
                    f"  - {p['error_type']} in {p['tool_name']}: "
                    f"{p['count']} occurrences"
                )
        if self.guardrails_added:
            lines.append("\nNew Guardrails:")
            for g in self.guardrails_added:
                lines.append(f"  - {g}")
        if self.recommendations:
            lines.append("\nRecommendations:")
            for r in self.recommendations:
                lines.append(f"  - {r}")
        return "\n".join(lines)


class SelfHealingService:
    """Analyzes failure patterns and generates guardrails to prevent recurrence."""

    PATTERN_THRESHOLD = 3  # Minimum occurrences to count as a recurring pattern

    def __init__(
        self,
        failures_path: Optional[Path] = None,
        guardrails_path: Optional[Path] = None,
    ):
        self._failures_path = failures_path or (
            config.workspace_root / "memory" / "metrics" / "failures.jsonl"
        )
        self._guardrails_path = guardrails_path or (
            config.workspace_root / "context" / "guardrails.md"
        )

    def _read_failures(self) -> list[dict]:
        """Read all failure entries from the JSONL file."""
        if not self._failures_path.exists():
            return []

        failures = []
        try:
            with open(self._failures_path, "r", encoding="utf-8") as f:
                for line_num, line in enumerate(f, 1):
                    stripped = line.strip()
                    if not stripped:
                        continue
                    try:
                        failures.append(json.loads(stripped))
                    except json.JSONDecodeError:
                        logger.warning(
                            f"Skipping malformed JSON on line {line_num} "
                            f"in {self._failures_path}"
                        )
        except IOError as e:
            logger.error(f"Could not read failures file: {e}")

        return failures

    def _group_failures(
        self, failures: list[dict]
    ) -> dict[tuple[str, str], list[dict]]:
        """Group failures by (error_type, tool_name)."""
        groups: dict[tuple[str, str], list[dict]] = {}
        for entry in failures:
            key = (
                entry.get("error_type", "Unknown"),
                entry.get("tool_name", "unknown"),
            )
            groups.setdefault(key, []).append(entry)
        return groups

    def _identify_patterns(
        self, groups: dict[tuple[str, str], list[dict]]
    ) -> list[dict]:
        """Identify recurring failure patterns that exceed the threshold."""
        patterns = []
        for (error_type, tool_name), entries in groups.items():
            if len(entries) >= self.PATTERN_THRESHOLD:
                # Extract a representative error message
                messages = [e.get("error_message", "") for e in entries]
                most_common_msg = Counter(messages).most_common(1)[0][0]

                patterns.append(
                    {
                        "error_type": error_type,
                        "tool_name": tool_name,
                        "count": len(entries),
                        "representative_message": most_common_msg[:200],
                        "first_seen": entries[0].get("timestamp", "unknown"),
                        "last_seen": entries[-1].get("timestamp", "unknown"),
                    }
                )

        # Sort by count descending
        patterns.sort(key=lambda p: p["count"], reverse=True)
        return patterns

    def _generate_guardrail(self, pattern: dict) -> str:
        """Generate a guardrail suggestion text from a failure pattern."""
        error_type = pattern["error_type"]
        tool_name = pattern["tool_name"]
        count = pattern["count"]
        msg = pattern["representative_message"]

        return (
            f"[Auto-detected] '{tool_name}' has failed {count} times with "
            f"{error_type}. Typical message: \"{msg}\". "
            f"Validate inputs and add error handling before calling this tool."
        )

    def _read_existing_guardrails(self) -> str:
        """Read current guardrails file content."""
        if not self._guardrails_path.exists():
            return ""
        try:
            return self._guardrails_path.read_text(encoding="utf-8")
        except IOError:
            return ""

    def _append_guardrails(self, new_guardrails: list[str]) -> list[str]:
        """Append new guardrails to the file, skipping duplicates.

        Returns the list of guardrails that were actually added.
        """
        if not new_guardrails:
            return []

        existing = self._read_existing_guardrails()
        added = []

        lines_to_add = []
        for guardrail in new_guardrails:
            # Check for duplicate by looking for the tool name + error type combo
            if guardrail not in existing:
                lines_to_add.append(f"- {guardrail}")
                added.append(guardrail)

        if not lines_to_add:
            return []

        self._guardrails_path.parent.mkdir(parents=True, exist_ok=True)

        content = existing
        if not content:
            content = "# Guardrails\n\nAutomatically detected rules to prevent recurring failures.\n"

        auto_section = "\n## Auto-Generated Guardrails\n"
        if auto_section.strip() not in content:
            content += f"\n{auto_section}\n"

        content += "\n".join(lines_to_add) + "\n"

        try:
            self._guardrails_path.write_text(content, encoding="utf-8")
            logger.info(f"Added {len(added)} new guardrails to {self._guardrails_path}")
        except IOError as e:
            logger.error(f"Could not write guardrails: {e}")
            return []

        return added

    def _generate_recommendations(self, patterns: list[dict]) -> list[str]:
        """Generate actionable recommendations from patterns."""
        recommendations = []

        for pattern in patterns:
            tool = pattern["tool_name"]
            error = pattern["error_type"]
            count = pattern["count"]

            if error in ("FileNotFoundError", "IOError", "PermissionError"):
                recommendations.append(
                    f"Add path validation before calling '{tool}' -- "
                    f"{count} file-system errors detected."
                )
            elif error in ("json.JSONDecodeError", "JSONDecodeError", "ValueError"):
                recommendations.append(
                    f"Add input sanitization/validation for '{tool}' -- "
                    f"{count} parsing errors detected."
                )
            elif error in ("TimeoutError", "ConnectionError", "ConnectionRefusedError"):
                recommendations.append(
                    f"Add retry logic with backoff for '{tool}' -- "
                    f"{count} network/timeout errors detected."
                )
            elif error in ("KeyError", "IndexError", "AttributeError"):
                recommendations.append(
                    f"Add defensive checks (key existence, bounds) before '{tool}' -- "
                    f"{count} access errors detected."
                )
            else:
                recommendations.append(
                    f"Investigate recurring {error} in '{tool}' ({count} failures). "
                    f"Consider wrapping with try/except and fallback logic."
                )

        if len(patterns) > 5:
            recommendations.append(
                "High number of distinct failure patterns detected. "
                "Consider a broader code review of tool integrations."
            )

        return recommendations

    def analyze_and_heal(self, auto_append: bool = True) -> HealingReport:
        """Run full self-healing analysis.

        Args:
            auto_append: If True, automatically append new guardrails to the
                guardrails file. If False, only return suggestions.

        Returns:
            A HealingReport with patterns, guardrails, and recommendations.
        """
        report = HealingReport()

        failures = self._read_failures()
        report.total_failures_analyzed = len(failures)

        if not failures:
            report.recommendations.append(
                "No failures recorded yet. System is operating cleanly."
            )
            return report

        groups = self._group_failures(failures)
        patterns = self._identify_patterns(groups)
        report.patterns_found = patterns

        if not patterns:
            report.recommendations.append(
                f"Analyzed {len(failures)} failures but no recurring patterns "
                f"found (threshold: {self.PATTERN_THRESHOLD}). "
                f"Individual failures across {len(groups)} categories."
            )
            return report

        # Generate guardrails for each pattern
        guardrail_suggestions = [self._generate_guardrail(p) for p in patterns]

        if auto_append:
            report.guardrails_added = self._append_guardrails(guardrail_suggestions)
        else:
            report.guardrails_added = []
            report.recommendations.extend(
                [f"Suggested guardrail: {g}" for g in guardrail_suggestions]
            )

        report.recommendations = self._generate_recommendations(patterns)

        return report
