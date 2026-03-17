"""DocGenerator — living documentation from decision history."""

import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

from config import config

logger = logging.getLogger(__name__)


class DocGenerator:
    """Generates contextual documentation based on the decision journal."""

    def __init__(self, decisions_dir: Optional[Path] = None):
        self._decisions_dir = decisions_dir or (
            config.workspace_root / "memory" / "decisions"
        )

    def _load_decisions(self) -> list[dict]:
        """Load and parse all decision markdown files.

        Returns:
            List of dicts with keys: path, filename, title, date, status,
            decision, alternatives, rationale, constraints, reversibility, raw.
        """
        decisions: list[dict] = []
        if not self._decisions_dir.exists():
            return decisions

        for md_file in sorted(self._decisions_dir.glob("*.md")):
            try:
                content = md_file.read_text(encoding="utf-8")
                parsed = self._parse_decision(content, md_file)
                if parsed:
                    decisions.append(parsed)
            except IOError as e:
                logger.error(f"Failed to read decision file {md_file}: {e}")

        return decisions

    def _parse_decision(self, content: str, file_path: Path) -> Optional[dict]:
        """Parse a decision markdown file into a structured dict."""
        lines = content.split("\n")

        result: dict = {
            "path": str(file_path),
            "filename": file_path.name,
            "raw": content,
            "title": "",
            "date": "",
            "status": "Active",
            "decision": "",
            "alternatives": "",
            "rationale": "",
            "constraints": "",
            "reversibility": "",
        }

        current_section: Optional[str] = None
        section_content: list[str] = []

        for line in lines:
            stripped = line.strip()

            # Title (H1)
            if stripped.startswith("# ") and not result["title"]:
                result["title"] = stripped[2:].strip()
                continue

            # Metadata
            if stripped.startswith("**Date:**"):
                result["date"] = stripped.replace("**Date:**", "").strip()
                continue
            if stripped.startswith("**Status:**"):
                result["status"] = stripped.replace("**Status:**", "").strip()
                continue

            # Section headers (H2)
            if stripped.startswith("## "):
                # Save previous section
                if current_section:
                    result[current_section] = "\n".join(section_content).strip()
                section_name = stripped[3:].strip().lower()
                section_content = []
                if "decision" in section_name and "alternative" not in section_name:
                    current_section = "decision"
                elif "alternative" in section_name:
                    current_section = "alternatives"
                elif "rationale" in section_name:
                    current_section = "rationale"
                elif "constraint" in section_name:
                    current_section = "constraints"
                elif "revers" in section_name:
                    current_section = "reversibility"
                else:
                    current_section = None
                continue

            if current_section is not None:
                section_content.append(line)

        # Save last section
        if current_section:
            result[current_section] = "\n".join(section_content).strip()

        return result if result["title"] else None

    def generate_file_context(self, file_path: str) -> str:
        """Find all decisions relevant to a file and generate contextual documentation.

        Args:
            file_path: Path to the file to document.

        Returns:
            Markdown documentation explaining why the code looks the way it does.
        """
        decisions = self._load_decisions()
        if not decisions:
            return (
                f"# Context for `{file_path}`\n\n"
                "No decision records found. Start recording decisions to build "
                "contextual documentation automatically."
            )

        # Find relevant decisions by matching file path components and keywords
        file_name = Path(file_path).name
        file_stem = Path(file_path).stem
        file_parts = set(Path(file_path).parts)
        file_keywords = set(file_stem.lower().replace("-", "_").split("_"))

        relevant: list[tuple[float, dict]] = []
        for decision in decisions:
            score = 0.0
            text = (
                f"{decision['title']} {decision['decision']} "
                f"{decision['rationale']} {decision['alternatives']}"
            ).lower()

            # Check for file name mention
            if file_name.lower() in text:
                score += 1.0
            if file_stem.lower() in text:
                score += 0.5

            # Check for keyword overlap
            for keyword in file_keywords:
                if len(keyword) >= 3 and keyword in text:
                    score += 0.2

            # Check for directory mentions
            for part in file_parts:
                if len(part) >= 3 and part.lower() in text:
                    score += 0.15

            if score > 0.1:
                relevant.append((score, decision))

        relevant.sort(key=lambda x: x[0], reverse=True)

        doc_parts = [f"# Context for `{file_path}`\n"]
        doc_parts.append(
            f"*Generated {datetime.now().strftime('%Y-%m-%d %H:%M')} "
            f"from {len(relevant)} related decisions.*\n"
        )

        if not relevant:
            doc_parts.append(
                "No directly related decisions found. This file may predate "
                "the decision journal or may not have been the subject of "
                "recorded architectural decisions.\n"
            )
        else:
            doc_parts.append("## Why This Code Exists\n")
            for score, decision in relevant[:5]:
                doc_parts.append(f"### {decision['title']}")
                doc_parts.append(f"*({decision['date']}, {decision['status']})*\n")
                if decision["decision"]:
                    doc_parts.append(f"**Decision:** {decision['decision']}\n")
                if decision["rationale"]:
                    doc_parts.append(f"**Rationale:** {decision['rationale']}\n")
                if decision["alternatives"]:
                    doc_parts.append(
                        f"**Alternatives considered:** {decision['alternatives']}\n"
                    )
                doc_parts.append("")

        return "\n".join(doc_parts)

    def generate_architecture_overview(self) -> str:
        """Read all decisions and produce a high-level architecture document.

        Returns:
            Markdown architecture overview.
        """
        decisions = self._load_decisions()

        doc_parts = ["# Architecture Overview\n"]
        doc_parts.append(
            f"*Generated {datetime.now().strftime('%Y-%m-%d %H:%M')} "
            f"from {len(decisions)} recorded decisions.*\n"
        )

        if not decisions:
            doc_parts.append(
                "No architectural decisions have been recorded yet. "
                "Use `save_decision` to start building the architecture journal.\n"
            )
            return "\n".join(doc_parts)

        # Group decisions by status
        active: list[dict] = []
        superseded: list[dict] = []
        for d in decisions:
            if d["status"].lower() == "active":
                active.append(d)
            else:
                superseded.append(d)

        doc_parts.append("## Active Decisions\n")
        if active:
            for d in active:
                doc_parts.append(f"### {d['title']}")
                doc_parts.append(f"*{d['date']}*\n")
                doc_parts.append(f"{d['decision']}\n")
                if d["rationale"]:
                    doc_parts.append(f"> **Why:** {d['rationale']}\n")
                doc_parts.append("")
        else:
            doc_parts.append("No active decisions recorded.\n")

        if superseded:
            doc_parts.append("## Superseded / Revised Decisions\n")
            for d in superseded:
                doc_parts.append(
                    f"- ~~{d['title']}~~ ({d['date']}, {d['status']})"
                )
            doc_parts.append("")

        # Key themes
        doc_parts.append("## Key Themes\n")
        all_text = " ".join(d["decision"] + " " + d["rationale"] for d in active)
        # Simple keyword frequency for themes
        themes = _extract_themes(all_text)
        if themes:
            for theme, count in themes[:5]:
                doc_parts.append(f"- **{theme}** (mentioned {count} times)")
        else:
            doc_parts.append("Not enough data to extract themes.")

        doc_parts.append("")
        return "\n".join(doc_parts)

    def generate_changelog_entry(
        self, changes: list[str], decisions_referenced: list[str]
    ) -> str:
        """Create a changelog entry linking changes to their motivating decisions.

        Args:
            changes: List of change descriptions.
            decisions_referenced: List of decision filenames or titles to reference.

        Returns:
            Markdown changelog entry.
        """
        decisions = self._load_decisions()
        date = datetime.now().strftime("%Y-%m-%d")

        entry_parts = [f"## [{date}]\n"]

        # List changes
        entry_parts.append("### Changes\n")
        for change in changes:
            entry_parts.append(f"- {change}")
        entry_parts.append("")

        # Link to decisions
        if decisions_referenced:
            entry_parts.append("### Related Decisions\n")
            for ref in decisions_referenced:
                ref_lower = ref.lower()
                matched = None
                for d in decisions:
                    if (
                        ref_lower in d["filename"].lower()
                        or ref_lower in d["title"].lower()
                    ):
                        matched = d
                        break

                if matched:
                    entry_parts.append(
                        f"- **{matched['title']}** ({matched['date']}): "
                        f"{matched['decision'][:120]}..."
                    )
                else:
                    entry_parts.append(f"- {ref} (decision record not found)")
            entry_parts.append("")

        return "\n".join(entry_parts)


def _extract_themes(text: str) -> list[tuple[str, int]]:
    """Extract recurring theme keywords from text.

    Returns:
        List of (keyword, count) tuples sorted by count descending.
    """
    import re
    from collections import Counter

    # Common stop words to exclude
    stop_words = {
        "the", "and", "for", "that", "this", "with", "from", "are", "was",
        "will", "have", "has", "been", "not", "but", "can", "use", "all",
        "more", "some", "than", "any", "also", "into", "when", "what",
        "which", "would", "should", "could", "does", "did", "its", "our",
        "one", "two", "each", "other", "about", "over", "such", "very",
        "just", "most", "being", "only", "using", "make", "like", "need",
        "none", "noted",
    }

    words = re.findall(r"[a-z]{4,}", text.lower())
    filtered = [w for w in words if w not in stop_words]
    counts = Counter(filtered)
    return counts.most_common(10)
