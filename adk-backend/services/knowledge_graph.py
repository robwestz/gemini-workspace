"""Knowledge graph service for cross-project knowledge transfer.

Parses memory/lessons.md into structured entries and provides search,
relation-finding, and import/export capabilities using simple text matching.
"""

import json
import logging
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

from config import config

logger = logging.getLogger(__name__)


@dataclass
class LessonEntry:
    """A single parsed lesson from the lessons file."""

    timestamp: str
    category: str
    text: str
    context: Optional[str] = None
    project: Optional[str] = None


class KnowledgeGraphService:
    """Enables cross-project knowledge transfer by parsing and querying lessons.

    Reads memory/lessons.md, parses entries into structured LessonEntry objects,
    and provides methods for searching, relating, and transferring knowledge
    across projects.
    """

    # Pattern: - [2024-01-15 10:30] Lesson text (Context: some context) @project
    _ENTRY_PATTERN = re.compile(
        r"^-\s+\[(\d{4}-\d{2}-\d{2}(?:\s+\d{2}:\d{2})?)\]\s+"  # timestamp
        r"(.+?)$",                                                # rest of line
        re.MULTILINE,
    )
    _CONTEXT_PATTERN = re.compile(r"\(Context:\s*(.+?)\)\s*$")
    _PROJECT_PATTERN = re.compile(r"@(\w[\w-]*)")

    def __init__(self, lessons_path: Optional[Path] = None) -> None:
        self._lessons_path = lessons_path or (
            config.workspace_root / config.memory_dir / "lessons.md"
        )

    # ------------------------------------------------------------------
    # Parsing
    # ------------------------------------------------------------------

    def _parse_lessons(self) -> list[LessonEntry]:
        """Parse the lessons.md file into structured entries."""
        if not self._lessons_path.exists():
            logger.warning("Lessons file not found: %s", self._lessons_path)
            return []

        try:
            content = self._lessons_path.read_text(encoding="utf-8")
        except IOError as exc:
            logger.error("Failed to read lessons file: %s", exc)
            return []

        entries: list[LessonEntry] = []
        current_category = "uncategorized"

        for line in content.split("\n"):
            # Detect category headers (## Category)
            stripped = line.strip()
            if stripped.startswith("## "):
                current_category = stripped[3:].strip()
                continue

            match = self._ENTRY_PATTERN.match(stripped)
            if not match:
                continue

            timestamp = match.group(1)
            rest = match.group(2)

            # Extract optional context
            context_match = self._CONTEXT_PATTERN.search(rest)
            context_text: Optional[str] = None
            if context_match:
                context_text = context_match.group(1)
                rest = rest[: context_match.start()].strip()

            # Extract project tags
            project_tags = self._PROJECT_PATTERN.findall(rest)
            project = project_tags[0] if project_tags else None

            entries.append(
                LessonEntry(
                    timestamp=timestamp,
                    category=current_category,
                    text=rest,
                    context=context_text,
                    project=project,
                )
            )

        return entries

    # ------------------------------------------------------------------
    # Search
    # ------------------------------------------------------------------

    def search(
        self,
        keyword: Optional[str] = None,
        category: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
    ) -> list[LessonEntry]:
        """Search lessons by keyword, category, or date range.

        Args:
            keyword: Case-insensitive substring to search in lesson text.
            category: Exact category name to filter by.
            date_from: Inclusive start date (YYYY-MM-DD).
            date_to: Inclusive end date (YYYY-MM-DD).

        Returns:
            List of matching LessonEntry objects.
        """
        entries = self._parse_lessons()
        results: list[LessonEntry] = []

        for entry in entries:
            if keyword and keyword.lower() not in entry.text.lower():
                continue
            if category and entry.category.lower() != category.lower():
                continue
            if date_from and entry.timestamp[:10] < date_from:
                continue
            if date_to and entry.timestamp[:10] > date_to:
                continue
            results.append(entry)

        return results

    # ------------------------------------------------------------------
    # Related lessons
    # ------------------------------------------------------------------

    @staticmethod
    def _tokenize(text: str) -> set[str]:
        """Extract meaningful tokens from text for comparison."""
        stop_words = {
            "the", "a", "an", "is", "are", "was", "were", "be", "been",
            "being", "have", "has", "had", "do", "does", "did", "will",
            "would", "could", "should", "may", "might", "shall", "can",
            "to", "of", "in", "for", "on", "with", "at", "by", "from",
            "as", "into", "through", "during", "before", "after", "and",
            "but", "or", "not", "no", "so", "if", "than", "too", "very",
            "just", "about", "it", "its", "that", "this", "these", "those",
        }
        words = re.findall(r"[a-z0-9_]+", text.lower())
        return {w for w in words if len(w) > 2 and w not in stop_words}

    def _score_relevance(self, query_tokens: set[str], entry: LessonEntry) -> float:
        """Score how relevant an entry is to a set of query tokens."""
        entry_tokens = self._tokenize(entry.text)
        if entry.context:
            entry_tokens |= self._tokenize(entry.context)
        if entry.category:
            entry_tokens |= self._tokenize(entry.category)

        if not entry_tokens or not query_tokens:
            return 0.0

        overlap = query_tokens & entry_tokens
        # Jaccard-like score weighted toward query coverage
        query_coverage = len(overlap) / len(query_tokens) if query_tokens else 0.0
        entry_coverage = len(overlap) / len(entry_tokens) if entry_tokens else 0.0
        return 0.7 * query_coverage + 0.3 * entry_coverage

    def find_related(self, query: str, top_n: int = 5) -> list[LessonEntry]:
        """Find the most relevant lessons for a query string.

        Args:
            query: Free-text search query.
            top_n: Maximum number of results to return.

        Returns:
            List of LessonEntry objects sorted by relevance (highest first).
        """
        entries = self._parse_lessons()
        query_tokens = self._tokenize(query)
        if not query_tokens:
            return []

        scored = [
            (self._score_relevance(query_tokens, entry), entry) for entry in entries
        ]
        scored.sort(key=lambda pair: pair[0], reverse=True)

        return [entry for score, entry in scored[:top_n] if score > 0.0]

    # ------------------------------------------------------------------
    # Cross-project insights
    # ------------------------------------------------------------------

    def get_cross_project_insights(self, project_name: str) -> list[LessonEntry]:
        """Find lessons from projects other than the specified one.

        Args:
            project_name: The current project name. Lessons tagged with
                other @project names are returned.

        Returns:
            List of LessonEntry objects from other projects.
        """
        entries = self._parse_lessons()
        return [
            entry
            for entry in entries
            if entry.project and entry.project.lower() != project_name.lower()
        ]

    # ------------------------------------------------------------------
    # Export / Import
    # ------------------------------------------------------------------

    def export_knowledge_bundle(self, categories: list[str]) -> dict:
        """Create a portable JSON bundle of selected knowledge categories.

        Args:
            categories: List of category names to include.

        Returns:
            Dictionary with metadata and entries, suitable for JSON serialization.
        """
        entries = self._parse_lessons()
        category_lower = {c.lower() for c in categories}

        selected = [
            entry for entry in entries if entry.category.lower() in category_lower
        ]

        bundle = {
            "exported_at": datetime.now().isoformat(),
            "source": str(self._lessons_path),
            "categories": categories,
            "entry_count": len(selected),
            "entries": [asdict(entry) for entry in selected],
        }
        return bundle

    def export_knowledge_bundle_to_file(
        self, categories: list[str], output_path: Path
    ) -> Path:
        """Export a knowledge bundle to a JSON file.

        Args:
            categories: List of category names to include.
            output_path: Destination file path.

        Returns:
            The path to the written file.
        """
        bundle = self.export_knowledge_bundle(categories)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(bundle, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        logger.info(
            "Exported %d entries to %s", bundle["entry_count"], output_path
        )
        return output_path

    def import_knowledge_bundle(self, bundle_path: str) -> int:
        """Merge external knowledge from a JSON bundle into local lessons.md.

        Args:
            bundle_path: Path to a JSON bundle file created by export_knowledge_bundle.

        Returns:
            Number of new entries imported (duplicates are skipped).

        Raises:
            FileNotFoundError: If the bundle file does not exist.
            json.JSONDecodeError: If the bundle file is not valid JSON.
        """
        path = Path(bundle_path)
        if not path.exists():
            raise FileNotFoundError(f"Bundle file not found: {bundle_path}")

        bundle = json.loads(path.read_text(encoding="utf-8"))
        entries_data = bundle.get("entries", [])

        if not entries_data:
            logger.info("Bundle contains no entries.")
            return 0

        # Load existing content to detect duplicates
        existing_content = ""
        if self._lessons_path.exists():
            existing_content = self._lessons_path.read_text(encoding="utf-8")

        imported = 0
        lines_to_append: dict[str, list[str]] = {}  # category -> lines

        for entry_dict in entries_data:
            entry = LessonEntry(**{
                k: v for k, v in entry_dict.items() if k in LessonEntry.__dataclass_fields__
            })

            # Build the formatted line for duplicate detection
            line = f"- [{entry.timestamp}] {entry.text}"
            if entry.context:
                line += f" (Context: {entry.context})"

            # Skip if this exact text is already present
            if line in existing_content:
                continue

            category = entry.category or "imported"
            lines_to_append.setdefault(category, []).append(line)
            imported += 1

        if imported == 0:
            logger.info("No new entries to import (all duplicates).")
            return 0

        # Append to lessons file
        content = existing_content
        for category, lines in lines_to_append.items():
            section_header = f"## {category}"
            if section_header in content:
                idx = content.index(section_header) + len(section_header)
                next_section = content.find("\n## ", idx)
                insert_text = "\n" + "\n".join(lines)
                if next_section == -1:
                    content += insert_text
                else:
                    content = (
                        content[:next_section] + insert_text + "\n" + content[next_section:]
                    )
            else:
                content += f"\n\n{section_header}\n" + "\n".join(lines) + "\n"

        self._lessons_path.parent.mkdir(parents=True, exist_ok=True)
        self._lessons_path.write_text(content, encoding="utf-8")
        logger.info("Imported %d new entries from bundle.", imported)
        return imported
