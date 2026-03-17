"""FunctionTool wrappers for knowledge, session, and intent services.

Exposes the KnowledgeGraphService, SessionContinuityService, and IntentChecker
as ADK FunctionTools that agents can invoke.
"""

import json
import logging
from pathlib import Path
from typing import Optional

from google.adk.tools import FunctionTool
from google.adk.tools.tool_context import ToolContext

from config import config
from services.intent_checker import IntentChecker
from services.knowledge_graph import KnowledgeGraphService
from services.session_continuity import SessionContinuityService

logger = logging.getLogger(__name__)


async def search_knowledge(
    query: str,
    category: Optional[str] = None,
    tool_context: Optional[ToolContext] = None,
) -> str:
    """Search the knowledge base for relevant lessons and insights.

    Args:
        query: Free-text search query to find relevant lessons.
        category: Optional category name to filter results.

    Returns:
        Formatted string of matching lessons, or a message if none found.
    """
    try:
        service = KnowledgeGraphService()

        # Use find_related for relevance-ranked results
        results = service.find_related(query, top_n=10)

        # Additionally filter by category if specified
        if category:
            results = [r for r in results if r.category.lower() == category.lower()]

        if not results:
            return f"No lessons found matching '{query}'" + (
                f" in category '{category}'" if category else ""
            ) + "."

        lines = [f"Found {len(results)} relevant lesson(s):\n"]
        for entry in results:
            line = f"- [{entry.timestamp}] **{entry.category}**: {entry.text}"
            if entry.context:
                line += f" (Context: {entry.context})"
            if entry.project:
                line += f" @{entry.project}"
            lines.append(line)

        return "\n".join(lines)
    except Exception as exc:
        logger.error("Error searching knowledge: %s", exc)
        return f"Error searching knowledge base: {exc}"


async def get_session_briefing(
    tool_context: Optional[ToolContext] = None,
) -> str:
    """Generate a comprehensive session briefing with context from previous sessions.

    Returns:
        Markdown-formatted briefing with retained context, active decisions,
        recent lessons, and unresolved issues.
    """
    try:
        service = SessionContinuityService()
        briefing = service.generate_briefing()
        return briefing
    except Exception as exc:
        logger.error("Error generating session briefing: %s", exc)
        return f"Error generating session briefing: {exc}"


async def check_intent_compatibility(
    change_description: str,
    files_changed: str,
    tool_context: Optional[ToolContext] = None,
) -> str:
    """Check if a proposed change is compatible with existing architectural decisions.

    Args:
        change_description: Natural language description of the proposed change.
        files_changed: Comma-separated list of file paths affected by the change.

    Returns:
        Formatted intent report with conflicts, related decisions, and recommendation.
    """
    try:
        checker = IntentChecker()
        file_list = [f.strip() for f in files_changed.split(",") if f.strip()]
        report = checker.check_intent(change_description, file_list)

        lines: list[str] = []

        # Recommendation
        emoji_map = {
            "proceed": "PROCEED",
            "review_needed": "REVIEW NEEDED",
            "blocked": "BLOCKED",
        }
        lines.append(f"**Recommendation:** {emoji_map.get(report.recommendation, report.recommendation)}")
        lines.append("")

        # Conflicts
        if report.conflicts:
            lines.append(f"**Potential Conflicts ({len(report.conflicts)}):**")
            for conflict in report.conflicts:
                lines.append(
                    f"- [{conflict.confidence:.0%} confidence] "
                    f"**{conflict.decision.title}**: {conflict.conflict_description}"
                )
            lines.append("")

        # Related decisions
        if report.related_decisions:
            lines.append(f"**Related Decisions ({len(report.related_decisions)}):**")
            for dec in report.related_decisions:
                lines.append(f"- **{dec.title}** ({dec.date}): {dec.decision[:100]}")
            lines.append("")

        if not report.conflicts and not report.related_decisions:
            lines.append("No conflicts or related decisions found.")

        return "\n".join(lines)
    except Exception as exc:
        logger.error("Error checking intent compatibility: %s", exc)
        return f"Error checking intent: {exc}"


async def export_knowledge(
    categories: str,
    output_path: str,
    tool_context: Optional[ToolContext] = None,
) -> str:
    """Export knowledge from specified categories to a JSON bundle.

    Args:
        categories: Comma-separated list of category names to export.
        output_path: File path where the JSON bundle will be saved.

    Returns:
        Confirmation message with export details.
    """
    try:
        service = KnowledgeGraphService()
        category_list = [c.strip() for c in categories.split(",") if c.strip()]

        if not category_list:
            return "Error: No categories specified. Provide comma-separated category names."

        output = Path(output_path)
        service.export_knowledge_bundle_to_file(category_list, output)

        # Read back to report stats
        bundle = json.loads(output.read_text(encoding="utf-8"))
        return (
            f"Exported {bundle['entry_count']} entries from categories "
            f"{category_list} to {output_path}"
        )
    except Exception as exc:
        logger.error("Error exporting knowledge: %s", exc)
        return f"Error exporting knowledge: {exc}"


async def find_stale_decisions(
    days: int = 30,
    tool_context: Optional[ToolContext] = None,
) -> str:
    """Find architectural decisions that may need review.

    Args:
        days: Age threshold in days. Decisions older than this are flagged.

    Returns:
        Formatted list of stale decisions with their age, or a message if none found.
    """
    try:
        service = SessionContinuityService()
        stale = service.detect_stale_decisions(days=days)

        if not stale:
            return f"No stale decisions found (threshold: {days} days)."

        lines = [f"**{len(stale)} decision(s) older than {days} days:**\n"]
        for dec in stale:
            title = dec.get("title", "Untitled")
            date = dec.get("date", "unknown")
            age = dec.get("age_days", "?")
            status = dec.get("status", "Active")
            lines.append(f"- **{title}** ({date}) - {age} days old - Status: {status}")

            # Show reversibility hint if available
            reversibility = dec.get("reversibility", "")
            if reversibility:
                lines.append(f"  Reversibility: {reversibility[:120]}")

        return "\n".join(lines)
    except Exception as exc:
        logger.error("Error finding stale decisions: %s", exc)
        return f"Error finding stale decisions: {exc}"


# Export as FunctionTools
search_knowledge_tool = FunctionTool(func=search_knowledge)
session_briefing_tool = FunctionTool(func=get_session_briefing)
intent_check_tool = FunctionTool(func=check_intent_compatibility)
export_knowledge_tool = FunctionTool(func=export_knowledge)
stale_decisions_tool = FunctionTool(func=find_stale_decisions)
