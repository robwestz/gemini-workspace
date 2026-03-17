"""Intent checker service for validating changes against the Decision Journal.

Reads decision files from memory/decisions/, parses their structure, and
checks proposed code changes for potential conflicts with existing
architectural decisions.
"""

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

from config import config

logger = logging.getLogger(__name__)


@dataclass
class Decision:
    """A parsed architectural decision from the Decision Journal."""

    filename: str
    title: str
    date: str
    decision: str
    alternatives: str
    rationale: str
    constraints: str
    reversibility: str
    status: str  # Active, Superseded, Under Review


@dataclass
class IntentConflict:
    """A potential conflict between a proposed change and an existing decision."""

    decision: Decision
    conflict_description: str
    confidence: float  # 0.0-1.0


@dataclass
class IntentReport:
    """Result of an intent compatibility check."""

    conflicts: list[IntentConflict] = field(default_factory=list)
    related_decisions: list[Decision] = field(default_factory=list)
    recommendation: str = "proceed"  # "proceed", "review_needed", "blocked"


class IntentChecker:
    """Validates code changes against the Decision Journal.

    Reads all decision files, extracts structured information, and uses
    keyword matching to detect potential conflicts between proposed changes
    and existing architectural decisions.
    """

    def __init__(self, decisions_dir: Optional[Path] = None) -> None:
        self._decisions_dir = decisions_dir or (
            config.workspace_root / config.memory_dir / "decisions"
        )

    # ------------------------------------------------------------------
    # Decision parsing
    # ------------------------------------------------------------------

    def _parse_decision_file(self, filepath: Path) -> Optional[Decision]:
        """Parse a single decision markdown file into a Decision object."""
        try:
            content = filepath.read_text(encoding="utf-8")
        except IOError as exc:
            logger.warning("Failed to read decision file %s: %s", filepath, exc)
            return None

        def extract_field(header: str) -> str:
            pattern = re.escape(header) + r"\n(.*?)(?=\n## |\Z)"
            match = re.search(pattern, content, re.DOTALL)
            return match.group(1).strip() if match else ""

        # Extract title
        title_match = re.search(r"^#\s+(.+)$", content, re.MULTILINE)
        title = title_match.group(1).strip() if title_match else filepath.stem

        # Extract date
        date_match = re.search(r"\*\*Date:\*\*\s*(.+)", content)
        date = date_match.group(1).strip() if date_match else ""

        # Extract status
        status_match = re.search(r"\*\*Status:\*\*\s*(.+)", content)
        status = status_match.group(1).strip() if status_match else "Active"

        return Decision(
            filename=filepath.name,
            title=title,
            date=date,
            decision=extract_field("## Decision"),
            alternatives=extract_field("## Alternatives Considered"),
            rationale=extract_field("## Rationale"),
            constraints=extract_field("## Constraints"),
            reversibility=extract_field("## Reversibility"),
            status=status,
        )

    def _load_all_decisions(self) -> list[Decision]:
        """Load all decision files from the decisions directory."""
        if not self._decisions_dir.exists():
            return []

        decisions: list[Decision] = []
        for filepath in sorted(self._decisions_dir.glob("*.md")):
            parsed = self._parse_decision_file(filepath)
            if parsed:
                decisions.append(parsed)

        return decisions

    # ------------------------------------------------------------------
    # Keyword extraction and matching
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_keywords(text: str) -> set[str]:
        """Extract meaningful keywords from text for matching."""
        stop_words = {
            "the", "a", "an", "is", "are", "was", "were", "be", "been",
            "being", "have", "has", "had", "do", "does", "did", "will",
            "would", "could", "should", "may", "might", "shall", "can",
            "to", "of", "in", "for", "on", "with", "at", "by", "from",
            "as", "into", "through", "during", "before", "after", "and",
            "but", "or", "not", "no", "so", "if", "than", "too", "very",
            "just", "about", "it", "its", "that", "this", "these", "those",
            "none", "noted", "when", "what", "which", "who", "how", "any",
            "all", "each", "every", "some", "more", "most", "other", "such",
        }
        words = re.findall(r"[a-z0-9_.-]+", text.lower())
        return {w for w in words if len(w) > 2 and w not in stop_words}

    @staticmethod
    def _extract_tech_terms(text: str) -> set[str]:
        """Extract technology-specific terms that carry higher weight."""
        # Common tech patterns: framework names, file extensions, architectural terms
        patterns = [
            r"\b(?:react|vue|angular|svelte|next\.?js|nuxt)\b",
            r"\b(?:python|typescript|javascript|rust|golang|java)\b",
            r"\b(?:postgres|mysql|sqlite|mongodb|redis|dynamodb)\b",
            r"\b(?:docker|kubernetes|k8s|terraform|aws|gcp|azure)\b",
            r"\b(?:rest|graphql|grpc|websocket|http|api)\b",
            r"\b(?:tailwind|styled-components|css-modules|sass)\b",
            r"\b(?:pytest|jest|vitest|mocha|cypress)\b",
            r"\b(?:pydantic|fastapi|flask|django|express)\b",
            r"\b(?:monolith|microservice|serverless|event-driven)\b",
            r"\b(?:sql|nosql|orm|migration|schema)\b",
            r"\b\.(?:py|ts|tsx|js|jsx|rs|go|java|md|yaml|yml|json|toml)\b",
        ]
        terms: set[str] = set()
        text_lower = text.lower()
        for pattern in patterns:
            for match in re.finditer(pattern, text_lower):
                terms.add(match.group(0))
        return terms

    def _compute_relevance(
        self,
        change_keywords: set[str],
        change_tech: set[str],
        file_keywords: set[str],
        decision: Decision,
    ) -> float:
        """Compute a relevance score between a change description and a decision."""
        # Combine all decision text
        decision_text = " ".join([
            decision.title,
            decision.decision,
            decision.alternatives,
            decision.rationale,
            decision.constraints,
            decision.reversibility,
        ])
        decision_keywords = self._extract_keywords(decision_text)
        decision_tech = self._extract_tech_terms(decision_text)

        if not decision_keywords:
            return 0.0

        # Keyword overlap
        all_change = change_keywords | file_keywords
        keyword_overlap = all_change & decision_keywords
        keyword_score = len(keyword_overlap) / max(len(all_change), 1)

        # Tech term overlap (higher weight)
        tech_overlap = change_tech & decision_tech
        tech_score = len(tech_overlap) / max(len(change_tech), 1) if change_tech else 0.0

        # Weighted combination
        return min(1.0, 0.5 * keyword_score + 0.5 * tech_score)

    def _detect_conflict(
        self,
        change_description: str,
        change_keywords: set[str],
        decision: Decision,
    ) -> Optional[str]:
        """Detect if a change might conflict with a decision.

        Returns a conflict description string if a potential conflict is found,
        or None if no conflict is detected.
        """
        desc_lower = change_description.lower()
        decision_text = (decision.decision + " " + decision.rationale).lower()

        # Check for contradictory patterns
        conflict_signals: list[str] = []

        # Pattern 1: Change mentions an alternative that was explicitly rejected
        alternatives_lower = decision.alternatives.lower()
        alt_keywords = self._extract_keywords(alternatives_lower)
        change_kw = self._extract_keywords(desc_lower)
        rejected_overlap = change_kw & alt_keywords - self._extract_keywords(decision_text)
        if len(rejected_overlap) >= 2:
            conflict_signals.append(
                f"Change may use rejected alternatives from decision '{decision.title}': "
                f"{', '.join(sorted(rejected_overlap)[:5])}"
            )

        # Pattern 2: Change replaces or removes something the decision established
        replace_words = {"replace", "remove", "delete", "drop", "migrate away", "switch from"}
        decision_keywords = self._extract_keywords(decision_text)
        for word in replace_words:
            if word in desc_lower:
                affected = change_kw & decision_keywords
                if len(affected) >= 2:
                    conflict_signals.append(
                        f"Change appears to {word} components related to "
                        f"decision '{decision.title}'"
                    )
                    break

        # Pattern 3: Change introduces technology in a domain the decision covers
        change_tech = self._extract_tech_terms(desc_lower)
        decision_tech = self._extract_tech_terms(decision_text)
        if change_tech and decision_tech:
            # Same domain but different tech
            new_tech = change_tech - decision_tech
            if new_tech and decision_tech:
                # Only flag if the domains overlap
                shared_context = change_kw & decision_keywords
                if len(shared_context) >= 2:
                    conflict_signals.append(
                        f"Change introduces {', '.join(sorted(new_tech)[:3])} "
                        f"in area covered by decision '{decision.title}' "
                        f"(which uses {', '.join(sorted(decision_tech)[:3])})"
                    )

        if conflict_signals:
            return "; ".join(conflict_signals)
        return None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def check_intent(
        self,
        change_description: str,
        files_changed: list[str],
    ) -> IntentReport:
        """Check if a proposed change is compatible with existing decisions.

        Args:
            change_description: Natural language description of the proposed change.
            files_changed: List of file paths affected by the change.

        Returns:
            IntentReport with conflicts, related decisions, and a recommendation.
        """
        decisions = self._load_all_decisions()
        if not decisions:
            return IntentReport(recommendation="proceed")

        # Active decisions only
        active = [d for d in decisions if d.status.lower() != "superseded"]

        change_keywords = self._extract_keywords(change_description)
        change_tech = self._extract_tech_terms(change_description)

        # Extract keywords from file paths
        file_text = " ".join(files_changed)
        file_keywords = self._extract_keywords(file_text)

        conflicts: list[IntentConflict] = []
        related: list[Decision] = []

        for decision in active:
            relevance = self._compute_relevance(
                change_keywords, change_tech, file_keywords, decision
            )

            if relevance < 0.1:
                continue

            # This decision is related
            related.append(decision)

            # Check for actual conflicts
            conflict_desc = self._detect_conflict(
                change_description, change_keywords, decision
            )
            if conflict_desc and relevance >= 0.2:
                conflicts.append(
                    IntentConflict(
                        decision=decision,
                        conflict_description=conflict_desc,
                        confidence=min(1.0, relevance * 1.5),
                    )
                )

        # Determine recommendation
        if not conflicts:
            recommendation = "proceed"
        elif any(c.confidence >= 0.7 for c in conflicts):
            recommendation = "blocked"
        else:
            recommendation = "review_needed"

        return IntentReport(
            conflicts=conflicts,
            related_decisions=related,
            recommendation=recommendation,
        )

    def get_active_decisions(self) -> list[Decision]:
        """Return all non-superseded decisions.

        Returns:
            List of Decision objects with status other than 'Superseded'.
        """
        decisions = self._load_all_decisions()
        return [d for d in decisions if d.status.lower() != "superseded"]

    def suggest_decision_update(self, decision_file: str, reason: str) -> str:
        """Append a review note to an existing decision file.

        Args:
            decision_file: Filename of the decision (e.g., '2024-01-15-use-fastapi.md').
            reason: Reason for suggesting a review.

        Returns:
            Confirmation message or error string.
        """
        filepath = self._decisions_dir / decision_file
        if not filepath.exists():
            return f"Decision file not found: {decision_file}"

        try:
            content = filepath.read_text(encoding="utf-8")
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
            review_note = (
                f"\n\n## Review Notes\n"
                f"- [{timestamp}] Review suggested: {reason}\n"
            )

            # Check if review notes section already exists
            if "## Review Notes" in content:
                # Append to existing section
                content += f"- [{timestamp}] Review suggested: {reason}\n"
            else:
                content += review_note

            filepath.write_text(content, encoding="utf-8")
            return f"Review note added to {decision_file}: {reason}"
        except IOError as exc:
            return f"Error updating decision file: {exc}"
