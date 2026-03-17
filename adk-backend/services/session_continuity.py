"""Session continuity service for cognitive continuity across sessions.

Parses memory/log.md for Retain-bullets, aggregates context from decisions
and lessons, and generates briefings for new session prompts.
"""

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from config import config

logger = logging.getLogger(__name__)


@dataclass
class RetainBullet:
    """A parsed Retain-bullet from the session log.

    Types:
        W  - World fact
        B  - Biographical
        O  - Opinion (with confidence)
        S  - Summary
    """

    type: str  # W, B, O, S
    entity: Optional[str]
    text: str
    confidence: Optional[float] = None  # For O-type bullets


@dataclass
class SessionContext:
    """Aggregated context from the memory system for session continuity."""

    last_session_date: Optional[str]
    retain_bullets: list[RetainBullet] = field(default_factory=list)
    active_decisions: list[dict] = field(default_factory=list)
    recent_lessons: list[str] = field(default_factory=list)
    unresolved_issues: list[str] = field(default_factory=list)


class SessionContinuityService:
    """Provides cognitive continuity across agent sessions.

    Parses the session log for Retain-bullets, reads decision files,
    and generates structured briefings that can be injected into new
    session prompts.
    """

    # Matches retain bullets like:
    #   - W @vercel: Deploy preview skapas automatiskt per PR
    #   - O(c=0.9) @robin: Prefers Tailwind over styled-components
    #   - B @opcode: Fixed swarm failures
    #   - S: Summary of session work
    _RETAIN_PATTERN = re.compile(
        r"^-\s+"
        r"(W|B|S|O(?:\(c=(\d+\.\d+)\))?)"  # type (with optional confidence)
        r"(?:\s+(@\w[\w-]*))?"               # optional entity tag
        r":\s*(.+)$"                          # text after colon
    )

    # Session date header pattern: ### 2024-01-15 or ## 2024-01-15
    _SESSION_DATE_PATTERN = re.compile(r"^#{2,3}\s+(\d{4}-\d{2}-\d{2})")

    # Unresolved issue markers in the log
    _ISSUE_PATTERN = re.compile(
        r"^-\s+\[.*?\].*?\b(?:TODO|FIXME|UNRESOLVED|BLOCKED|ISSUE)\b.*$",
        re.IGNORECASE,
    )

    def __init__(
        self,
        log_path: Optional[Path] = None,
        decisions_dir: Optional[Path] = None,
        lessons_path: Optional[Path] = None,
    ) -> None:
        memory_root = config.workspace_root / config.memory_dir
        self._log_path = log_path or (memory_root / "log.md")
        self._decisions_dir = decisions_dir or (memory_root / "decisions")
        self._lessons_path = lessons_path or (memory_root / "lessons.md")

    # ------------------------------------------------------------------
    # Retain-bullet parsing
    # ------------------------------------------------------------------

    def _parse_retain_bullets(self, content: str) -> list[RetainBullet]:
        """Extract all Retain-bullets from the log content."""
        bullets: list[RetainBullet] = []
        in_retain_section = False

        for line in content.split("\n"):
            stripped = line.strip()

            # Detect ### Retain headers
            if stripped.lower() == "### retain":
                in_retain_section = True
                continue

            # Exit retain section on next header
            if stripped.startswith("#") and in_retain_section:
                in_retain_section = False
                continue

            if not in_retain_section:
                continue

            match = self._RETAIN_PATTERN.match(stripped)
            if not match:
                continue

            raw_type = match.group(1)
            confidence_str = match.group(2)
            entity = match.group(3)
            text = match.group(4).strip()

            # Normalize type: "O(c=0.9)" -> "O"
            bullet_type = raw_type[0]

            confidence: Optional[float] = None
            if confidence_str:
                try:
                    confidence = float(confidence_str)
                except ValueError:
                    pass

            # Strip leading @ from entity if present
            if entity and entity.startswith("@"):
                entity = entity[1:]

            bullets.append(
                RetainBullet(
                    type=bullet_type,
                    entity=entity,
                    text=text,
                    confidence=confidence,
                )
            )

        return bullets

    def _find_last_session_date(self, content: str) -> Optional[str]:
        """Find the most recent session date header in the log."""
        dates: list[str] = []
        for match in self._SESSION_DATE_PATTERN.finditer(content):
            dates.append(match.group(1))
        return dates[-1] if dates else None

    def _find_unresolved_issues(self, content: str) -> list[str]:
        """Find log entries flagged as unresolved issues."""
        issues: list[str] = []
        for match in self._ISSUE_PATTERN.finditer(content):
            issues.append(match.group(0).strip().lstrip("- "))
        return issues

    # ------------------------------------------------------------------
    # Decision parsing
    # ------------------------------------------------------------------

    def _parse_decision_file(self, filepath: Path) -> dict:
        """Parse a decision markdown file into a dictionary."""
        try:
            content = filepath.read_text(encoding="utf-8")
        except IOError as exc:
            logger.warning("Failed to read decision file %s: %s", filepath, exc)
            return {}

        decision: dict = {"filename": filepath.name}

        # Extract title from first H1
        title_match = re.search(r"^#\s+(.+)$", content, re.MULTILINE)
        if title_match:
            decision["title"] = title_match.group(1).strip()

        # Extract date
        date_match = re.search(r"\*\*Date:\*\*\s*(.+)", content)
        if date_match:
            decision["date"] = date_match.group(1).strip()

        # Extract status
        status_match = re.search(r"\*\*Status:\*\*\s*(.+)", content)
        if status_match:
            decision["status"] = status_match.group(1).strip()

        # Extract sections
        sections = {
            "decision": "## Decision",
            "alternatives": "## Alternatives Considered",
            "rationale": "## Rationale",
            "constraints": "## Constraints",
            "reversibility": "## Reversibility",
        }
        for key, header in sections.items():
            pattern = re.escape(header) + r"\n(.*?)(?=\n## |\Z)"
            section_match = re.search(pattern, content, re.DOTALL)
            if section_match:
                decision[key] = section_match.group(1).strip()

        return decision

    def _load_active_decisions(self) -> list[dict]:
        """Load all non-superseded decisions from the decisions directory."""
        if not self._decisions_dir.exists():
            return []

        decisions: list[dict] = []
        for filepath in sorted(self._decisions_dir.glob("*.md")):
            parsed = self._parse_decision_file(filepath)
            if parsed and parsed.get("status", "Active").lower() != "superseded":
                decisions.append(parsed)

        return decisions

    # ------------------------------------------------------------------
    # Recent lessons
    # ------------------------------------------------------------------

    def _load_recent_lessons(self, max_entries: int = 10) -> list[str]:
        """Load the most recent lesson entries."""
        if not self._lessons_path.exists():
            return []

        try:
            content = self._lessons_path.read_text(encoding="utf-8")
        except IOError:
            return []

        # Find all lesson lines
        lesson_lines = re.findall(
            r"^-\s+\[.+?\]\s+.+$", content, re.MULTILINE
        )
        return lesson_lines[-max_entries:]

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def build_context(self) -> SessionContext:
        """Build a complete SessionContext from all memory sources.

        Returns:
            SessionContext with retain bullets, decisions, lessons, and issues.
        """
        log_content = ""
        if self._log_path.exists():
            try:
                log_content = self._log_path.read_text(encoding="utf-8")
            except IOError as exc:
                logger.error("Failed to read log file: %s", exc)

        return SessionContext(
            last_session_date=self._find_last_session_date(log_content),
            retain_bullets=self._parse_retain_bullets(log_content),
            active_decisions=self._load_active_decisions(),
            recent_lessons=self._load_recent_lessons(),
            unresolved_issues=self._find_unresolved_issues(log_content),
        )

    def generate_briefing(self) -> str:
        """Generate a markdown briefing for injection into a new session prompt.

        Returns:
            Formatted markdown string with session context summary.
        """
        ctx = self.build_context()

        sections: list[str] = ["# Session Briefing", ""]

        # Last session
        if ctx.last_session_date:
            sections.append(f"**Last session:** {ctx.last_session_date}")
            sections.append("")

        # Retain bullets
        if ctx.retain_bullets:
            sections.append("## Key Context (Retained)")
            for bullet in ctx.retain_bullets:
                prefix = bullet.type
                if bullet.confidence is not None:
                    prefix = f"O(c={bullet.confidence})"
                entity_str = f" @{bullet.entity}" if bullet.entity else ""
                sections.append(f"- {prefix}{entity_str}: {bullet.text}")
            sections.append("")

        # Active decisions
        if ctx.active_decisions:
            sections.append("## Active Decisions")
            for dec in ctx.active_decisions:
                title = dec.get("title", "Untitled")
                date = dec.get("date", "unknown")
                summary = dec.get("decision", "")[:120]
                sections.append(f"- **{title}** ({date}): {summary}")
            sections.append("")

        # Recent lessons
        if ctx.recent_lessons:
            sections.append("## Recent Lessons")
            for lesson in ctx.recent_lessons[-5:]:
                sections.append(lesson)
            sections.append("")

        # Unresolved issues
        if ctx.unresolved_issues:
            sections.append("## Unresolved Issues")
            for issue in ctx.unresolved_issues:
                sections.append(f"- {issue}")
            sections.append("")

        if len(sections) <= 2:
            sections.append("_No prior session context available._")

        return "\n".join(sections)

    def get_retain_bullets(
        self, entity: Optional[str] = None
    ) -> list[RetainBullet]:
        """Get retain bullets, optionally filtered by entity tag.

        Args:
            entity: Entity name to filter by (without @ prefix).
                If None, returns all bullets.

        Returns:
            List of matching RetainBullet objects.
        """
        log_content = ""
        if self._log_path.exists():
            try:
                log_content = self._log_path.read_text(encoding="utf-8")
            except IOError:
                return []

        bullets = self._parse_retain_bullets(log_content)

        if entity is None:
            return bullets

        entity_lower = entity.lower().lstrip("@")
        return [
            b for b in bullets
            if b.entity and b.entity.lower() == entity_lower
        ]

    def detect_stale_decisions(self, days: int = 30) -> list[dict]:
        """Find decisions older than N days that may need review.

        Args:
            days: Age threshold in days. Decisions older than this
                are considered stale.

        Returns:
            List of decision dicts with an added 'age_days' field.
        """
        cutoff = datetime.now() - timedelta(days=days)
        stale: list[dict] = []

        if not self._decisions_dir.exists():
            return stale

        for filepath in sorted(self._decisions_dir.glob("*.md")):
            parsed = self._parse_decision_file(filepath)
            if not parsed:
                continue

            # Skip already superseded decisions
            if parsed.get("status", "Active").lower() == "superseded":
                continue

            date_str = parsed.get("date", "")
            try:
                decision_date = datetime.strptime(date_str, "%Y-%m-%d")
            except ValueError:
                # If we can't parse the date, try extracting from filename
                date_match = re.match(r"(\d{4}-\d{2}-\d{2})", filepath.name)
                if date_match:
                    try:
                        decision_date = datetime.strptime(
                            date_match.group(1), "%Y-%m-%d"
                        )
                    except ValueError:
                        continue
                else:
                    continue

            if decision_date < cutoff:
                age_days = (datetime.now() - decision_date).days
                parsed["age_days"] = age_days
                stale.append(parsed)

        return stale
